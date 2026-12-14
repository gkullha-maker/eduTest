# 문제 1 원인 분석 - 상품 목록이 상품 수만큼 느려진다

코드는 고치지 않았다. 읽은 코드와 `harness/CONTRACT-1.md` 「재현」 표의 측정값만 근거로 썼다.

## 1. 왜 느린가

요청 주소에서 코드를 따라간 순서:

1. `catalog/urls.py:9` `/products/` -> `catalog.views.product_list`
2. `catalog/views.py:29` `Product.objects.filter(is_active=True).order_by("category__display_order", "name")`
   - `select_related` / `prefetch_related`가 없다. 쿼리 1번으로 상품만 가져온다.
3. `catalog/views.py:37` `category_nav()`: 종류별 판매 중 상품 수를 한 번에 센다(쿼리 1번).
4. `templates/catalog/product_list.html:5` `products|length`가 쿼리셋을 한 번 평가해 결과를 캐시한다. 이후 `for` 반복은 같은 결과를 쓴다(추가 쿼리 없음).
5. 같은 템플릿의 `{% for product in products %}`(17행) 안에서 상품마다 모델에 다시 묻는다.

| 템플릿 줄 | 호출 | 모델 코드 | 상품 1개당 쿼리 |
|---|---|---|---|
| 20 | `product.category.name` | FK 지연 로딩 | 1 |
| 23 | `product.ingredient_names` | `catalog/models.py:54` `self.ingredients.order_by("name")` | 1 |
| 24 | `product.stock_total` | `catalog/models.py:62` `self.stocks.filter(...).aggregate(...)` | 1 |
| 27 | `product.rating_summary` (조건식) | `catalog/models.py:68` `self.reviews.filter(...).aggregate(...)` | 1 |
| 27 | `product.rating_summary` (출력) | 같은 속성을 한 번 더 부른다 | 1 |
| | | 합계 | 5 |

원인: 상품마다 N+1 쿼리가 나간다(상품 1개당 5개). `order_by` / `filter` / `aggregate`는 호출할 때마다 DB에 새로 묻기 때문에, 미리 가져와 두는 방법(`prefetch_related`)을 써도 이 속성들은 그 결과를 쓰지 못한다. 그래서 뷰만 고쳐서는 안 되고 모델의 속성도 함께 봐야 한다.

### 계산한 쿼리 수와 잰 숫자

고정 쿼리: 상품 목록 1 + 종류 필터 1(`category_nav`) = 2. 종류를 고르면 `views.py:33`의 `get_object_or_404(Category)`가 1번 더 든다.

| 화면 | 계산 | 계산값 | 잰 값 | 맞나 |
|---|---|---|---|---|
| 케이크 (상품 20개) | 20 x 5 + 2 + 1 | 103 | 103 | 맞음 |
| 식빵 / 하드빵 (120개) | 120 x 5 + 2 + 1 | 603 | 603 | 맞음 |
| 전체 (600개) | 600 x 5 + 2 | 3,002 | 3,002 | 맞음 |

세 화면 모두 정확히 맞는다. 그래서 위 5가지가 원인의 전부다. 시간도 상품 수에 거의 비례해 늘었다(46.2ms, 263.6ms, 1,297.3ms).

## 2. 어떻게 고칠까 - 두 방법 비교

공통 제약: 쿼리 수를 상품 수와 무관하게 만든다. 값과 형식은 R1~R7 그대로다. 페이지를 나누지 않고(제약 1) 화면 결과를 저장해 두지 않는다(제약 2, R7).

| 구분 | 방법 A: 미리 가져와 모델 속성이 그 결과를 쓴다 | 방법 B: 뷰에서 계산해 템플릿이 새 이름을 쓴다 |
|---|---|---|
| 내용 | 뷰: `select_related("category")` + `prefetch_related`(재료, 재고+매장, 리뷰). 모델: 세 속성이 `.all()`로 읽어 파이썬에서 거르고 더한다(미리 가져온 결과를 쓰고, 안 가져왔어도 값은 같다) | 뷰: `annotate`로 재고 합 / 리뷰 합과 개수를 계산하고 재료는 `to_attr`로 가져온다. 템플릿: 새 이름으로 바꾸고 별점 글자 만드는 일을 다시 쓴다 |
| 바꾸는 파일 | 2개: `catalog/views.py` · `catalog/models.py` | 2개: `catalog/views.py` · `templates/catalog/product_list.html` |
| 예상 쿼리 수 | 상품 1 + 재료 1 + 재고 1 + 리뷰 1 + 종류 필터 1 = 5 (종류를 고르면 6) | 비슷하게 5~6 |
| 값이 그대로일 위험 | 낮다. R3 / R4 / R5 계산이 모델 한 곳에 그대로 남는다(반올림 `ROUND_HALF_UP`도 유지) | 높다. 재고 합과 리뷰 합을 한 쿼리에서 함께 `annotate`하면 조인이 곱해져 값이 부풀 수 있어(재고 2행 x 리뷰 3행이면 6배) 쿼리를 나눠야 한다. R5 반올림 규칙을 뷰나 템플릿에 한 번 더 써야 한다 |
| 다른 화면 영향 | 상품 상세의 별점이 같은 속성(`rating_summary`)을 쓰므로 영향을 받는다 | 상세 화면은 영향이 없다 |
| 규칙 중복 | 없다 | R5 별점 글자 만드는 규칙이 모델과 뷰에 두 벌이 된다 |

두 방법 모두 바꾸는 파일이 2개로 같다. 뷰만 고치는 방법은 없다(위 1절: `order_by` / `filter` / `aggregate`가 미리 가져온 결과를 못 쓴다). 템플릿만 고치는 방법도 없다.

### 추천: 방법 A

- 파일 수가 같으면 「화면 값을 그대로 두는 쪽」이 기준이다. 방법 A는 계산 규칙이 모델 한 곳에 남고 템플릿은 그대로다.
- 방법 B는 조인 곱 문제와 반올림 규칙 중복이라는 새 실수 자리를 만든다.
- 방법 A의 대가: 상세 화면의 별점(`rating_summary`)이 같은 코드를 쓰므로 함께 영향을 받는다. 이 값도 테스트로 지킨다.

방법 A를 구현할 때 알아 둘 점(코드는 고치지 않았다):

- 속성은 미리 가져오지 않은 곳(상품 상세)에서도 같은 값을 내야 한다. 그러려면 `order_by` / `filter` 대신 `.all()`로 읽고 파이썬에서 정렬 / 걸러내기를 한다.
- 재고는 `store__is_open=True`를 DB에서 거르지 말고, 재고와 매장을 함께 가져와(`select_related("store")`) 파이썬에서 `store.is_open`으로 거른다. 거른 쿼리셋을 미리 가져오면 상세 화면에서 휴업 매장 재고가 섞인다.
- 재료 이름은 파이썬 정렬(`sorted`)로 가나다순을 유지한다. 이 DB(SQLite)의 이진 비교와 한글 음절의 코드 순서가 같아 순서가 바뀌지 않는다(추측, 구현할 때 테스트로 확인).
- 별점은 `Decimal` + `ROUND_HALF_UP`을 그대로 쓴다(`round()` 금지, 4.25 -> 4.3).

## 3. 고치면 어디까지 영향이 가는가

`Product.ingredient_names` / `stock_total` / `rating_summary`를 쓰는 곳을 검색했다(`catalog`, `reservations`, `templates`, `bakery`).

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `views.py:product_list` | 상품 목록 | 목록 전체(R1, R2의 정렬 / 필터, 종류 필터) |
| `models.py:ingredient_names` | `product_list.html:23` | 상품 목록의 주요 재료 (R3) |
| `models.py:stock_total` | `product_list.html:24` | 상품 목록의 재고 / 품절 (R4) |
| `models.py:rating_summary` | `product_list.html:27`(2번), `product_detail.html:21` | 상품 목록의 별점 (R5), 상품 상세의 리뷰 머리 별점 |

- 함께 영향받는 화면: 상품 상세 `/products/<slug>/`의 리뷰 머리 별점(`templates/catalog/product_detail.html:21`). `ingredient_names`와 `stock_total`은 목록에서만 쓴다(상세는 `shop_views.py:24-26`에서 따로 계산한다).
- 영향을 받지 않는 화면: 홈(`category_nav`는 건드리지 않는다), 장바구니 / 주문, 픽업 예약(`reservations/views.py:21`은 `Product`를 쓰지만 세 속성을 쓰지 않는다).
- 제약: 재고 / 리뷰는 화면에서 저장해 두지 않고 요청마다 읽으므로 R7은 그대로 지켜진다(제약 2).

### 지킬 기능 후보

| 기능 | `notes/keep-1.md`에 있나 |
|---|---|
| 판매 중인 상품만 보인다 (R1) | 없다(예시 한 줄만 있다) |
| 종류 순서 / 상품명 가나다순 (R2) | 없다 |
| 주요 재료 3개까지 + 「외 N개」 (R3) | 없다 |
| 재고는 영업 매장만 더하고 0이면 「품절」 (R4) | 있다(예시 줄) |
| 별점은 숨김 리뷰를 뺀 평균 + 리뷰 수, 없으면 「리뷰 없음」 (R5, 반올림 경계 4.25 -> 4.3) | 없다 |
| 상품명을 누르면 상세로 간다 (R6) | 없다 |
| 재고 / 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7) | 없다 |
| 상품 상세에서 리뷰 머리 별점을 보여 주는 부분 | 없다 - 업무 규칙에 번호가 없는 새 기능이다. 같은 R5 계산을 쓰므로 함께 지켜야 한다 |

## 4. 바꿀 파일과 건드리지 않을 파일

### 바꿀 파일의 근거 - 쓰는 곳을 검색한 결과

| 검색어 | 나온 곳 | 뜻 |
|---|---|---|
| `ingredient_names`, `stock_total`, `rating_summary` | 정의: `catalog/models.py:52,60,66`. 사용: `templates/catalog/product_list.html:23,24,27`, `templates/catalog/product_detail.html:21` (그 밖에는 문서 / 메모뿐) | 세 속성을 부르는 코드는 템플릿 두 개뿐이다. 뷰, 다른 앱, 테스트 도구, seed는 부르지 않는다 |
| `.ingredients`, `.stocks`, `.reviews` | `catalog/models.py:54,62,68`(속성 안), `catalog/shop_views.py:24-26`(상세 화면이 직접), `catalog/seeding.py`, `catalog/tests/factories.py:48`(데이터 만들기) | 목록 화면에서 상품마다 DB에 묻는 곳은 `models.py`의 세 속성뿐이다. `shop_views.py`는 상세 화면을 따로 계산한다 |
| `product_list`, `catalog.views` | 정의: `catalog/views.py:27`. 연결: `catalog/urls.py:9`. 링크: `templates/` 여러 곳(`{% url 'catalog:product_list' %}`, 이동만 한다) | 이 목록 화면을 만드는 코드는 `views.py:product_list` 하나다 |
| `.category` | `templates/catalog/product_list.html:20`, `templates/catalog/product_detail.html:5,8`, `templates/reservations/new.html:15` | 카테고리 N+1은 `views.py`에서 `select_related("category")`로 풀린다. 예약 화면은 이미 `reservations/views.py:21`에서 쓴다 |

이 검색 결과에서 파일이 정해지는 이유:

- `catalog/views.py`: 미리 가져오기(`select_related` / `prefetch_related`)는 목록 쿼리셋(`views.py:29`)에 붙여야 한다. 그 쿼리셋을 만드는 코드가 여기 하나다.
- `catalog/models.py`: 상품마다 묻는 코드가 세 속성뿐이다. 속성이 `order_by` / `filter` / `aggregate`로 새로 물으면 뷰에서 미리 가져와도 쓰이지 않는다. 그래서 속성이 미리 가져온 결과(`.all()`)를 읽게 고쳐야 한다.
- `templates/catalog/product_list.html`: 속성을 부르기만 한다. 방법 A는 이 호출을 그대로 둔다.
- `catalog/shop_views.py`, `reservations/`: 세 속성을 부르지 않아 이번 수정과 이어지지 않는다.
- 이 근거는 검색으로 얻은 것이다. 수정한 뒤 실제로 쿼리 수가 줄고 값이 같은지는 4단계의 검사로 확인한다(아직 실행하지 않았다).

- 바꿀 파일(추천 방법 A): `catalog/views.py` · `catalog/models.py`
- 건드리지 않을 파일: `templates/catalog/product_list.html`(값이 그대로라 고칠 이유가 없다), `templates/catalog/product_detail.html`, `catalog/shop_views.py`, `catalog/urls.py`, `catalog/context_processors.py`, `catalog/templatetags/`, `reservations/`, `bakery/diagnostics.py`, `catalog/seeding.py`, 테스트 도구와 `harness/`의 `.py`
- 같은 화면의 회원가 칸(`show_member_price`)과 픽업 예약은 다른 요청이라 건드리지 않는다(`notes/problems.md` 제외 범위).
