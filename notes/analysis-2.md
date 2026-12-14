# 문제 2 원인 분석 - 골드 회원 금액이 화면마다 다르다

코드는 고치지 않았다. 읽은 코드와 `harness/CONTRACT-2.md` 「문제 기록」, `harness/results/2/measure-repro.json`의 측정값만 근거로 썼다.

## 1. 왜 다른가

요청 주소에서 코드를 따라간 순서:

| 화면 | 주소 연결 | 금액을 정하는 코드 | 할인율 출처 |
|---|---|---|---|
| 상품 목록의 회원가 칸 | `catalog/urls.py:9` -> `catalog/views.py:product_list` -> `templates/catalog/product_list.html:22` | `catalog/templatetags/member.py:16-18` | 설정을 읽음(`settings.MEMBER_DISCOUNT_RATES`, :16) |
| 상품 상세 | `catalog/urls.py:10` -> `shop_views.product_detail` | `catalog/shop_views.py:17-19` | 설정을 읽음(:17) |
| 장바구니 | `catalog/urls.py:12` -> `shop_views.cart_view` | `catalog/shop_views.py:68-70` | 코드에 `0.9`(:70) |
| 주문 완료 | `catalog/urls.py:15` -> `shop_views.order_create` -> `order_complete` | `catalog/shop_views.py:91-92` | 코드에 `0.9`(:92) |
| 헤더 배너 | `templates/base.html:57` -> `templates/partials/header_extra.html:11` | 문구 「골드 회원 10% 할인」 | 문구에 `10%`(:11) |

세 화면의 계산이 서로 다르다.

- 상세와 목록: 정수식 `price * (100 - rate) // 100` 뒤에 `- % 10`(10원 미만 버림, P2).
- 장바구니(`shop_views.py:70`): `Decimal(price * 0.9).quantize(Decimal("1E1"), rounding=ROUND_HALF_UP)`, 즉 10원 단위 반올림.
- 주문(`shop_views.py:92`): `int(price * 0.9) // 10 * 10`, 즉 버림. 이 상품에서는 우연히 규칙과 같은 값이 나온다.

### 계산한 금액과 잰 숫자 (호두 깜빠뉴 4,350원, 골드, 2개)

| 화면 | 계산 | 계산값 | 잰 값 | 맞나 |
|---|---|---|---|---|
| 상세 회원가 | 4,350 x 90 // 100 = 3,915, 3,915 - 3,915 % 10 | 3,910원 | 3,910원 | 맞음 |
| 장바구니 단가 | 4,350 x 0.9 = 3,915.0, 10원 단위 반올림(ROUND_HALF_UP) | 3,920원 | 3,920원 | 맞음 |
| 장바구니 합계 | 3,920 x 2 | 7,840원 | 7,840원 | 맞음 |
| 주문 단가 | int(3,915.0) // 10 x 10 | 3,910원 | 3,910원 | 맞음 |
| 주문 금액 | 3,910 x 2 | 7,820원 | 7,820원 | 맞음 |

상세 3,910원과 장바구니 3,920원이 모두 이 계산으로 나오므로 원인으로 확정한다. 목록 3,910원과 배너 「10%」도 잰 값과 같다. 규칙(P2)으로 계산한 값은 3,915 -> 3,910원, 합계 7,820원이라 장바구니만 규칙과 다르다.

### 할인율을 15%로 바꾸려면 몇 곳을 고치나

| 구분 | 곳 | 근거 |
|---|---|---|
| 설정 1곳 | `bakery/settings.py:69` | 제약 3: 값은 운영팀이 바꾼다(이번에는 바꾸지 않는다) |
| 설정을 반영하지 않는 곳 3곳 | `catalog/shop_views.py:70`, `catalog/shop_views.py:92`, `templates/partials/header_extra.html:11` | `measure-repro.json`의 하드코딩 3곳 |
| 합계 | 4곳 | 측정 「15%로 바꿀 곳」 4 = 설정 1 + (5 - 2) |

설정을 따르는 화면은 2/5(목록, 상세)이고 설정 참조는 2곳(`shop_views.py:17`, `member.py:16`)이다. `catalog/`의 `.py`와 `templates/`를 `MEMBER_DISCOUNT|discount|0.9|10%|gold`로 검색해도 같은 3곳뿐이다.

`shop_views.py:18-19`와 `member.py:17-18`에는 같은 「10원 미만 버림」 식이 두 벌 있다. 값은 같지만 제약 2와 맞지 않고, 설정 참조가 두 곳이라 검증 기준 G2(설정 참조 1곳)도 만족하지 못한다.

## 2. 어떻게 고칠까 - 두 방법 비교

공통 제약: 설정의 할인율 값은 바꾸지 않는다(제약 3). 설정 참조는 한 곳, 하드코딩은 0곳이 되어야 한다(제약 1, 2, G2). 뷰만 또는 템플릿만 고치는 방법은 없다(상세와 목록 필터에 규칙이 두 벌이고, 배너 값은 컨텍스트로 와야 한다).

| 구분 | 방법 A: 계산 모듈을 새로 만든다 | 방법 B: 템플릿 필터 파일에 계산을 모은다 |
|---|---|---|
| 내용 | `catalog/pricing.py`에 할인율 읽기와 회원가 계산(버림)을 한 벌 둔다. 상세, 장바구니, 주문, 목록 필터가 그 함수를 부른다. 컨텍스트 프로세서가 같은 모듈에서 할인율을 가져와 배너에 넘긴다 | `catalog/templatetags/member.py`의 함수를 공용으로 삼고 뷰가 그것을 가져다 쓴다. 컨텍스트 프로세서도 이 파일에서 할인율을 가져온다 |
| 바꾸는 파일 | 5개(새 파일 1): `catalog/pricing.py`, `catalog/shop_views.py`, `catalog/templatetags/member.py`, `catalog/context_processors.py`, `templates/partials/header_extra.html` | 4개: `shop_views.py`, `templatetags/member.py`, `context_processors.py`, `header_extra.html` |
| 화면 값이 그대로일 위험 | 낮다. 규칙이 한 함수이고 입력이 정수다 | 낮다 |
| 제약 2 충족 | 규칙이 화면 코드 밖 한 곳에 있다 | 규칙이 템플릿 필터 파일에 남고 뷰가 그것을 가져다 쓴다(뷰와 템플릿 어느 쪽 코드인지 애매하다) |

추천: 방법 A. 파일 수만 보면 B가 하나 적다. 하지만 제약 2가 막는 실수는 끝자리 처리 규칙을 화면 코드에 적어 설정과 화면이 어긋나는 것인데, B는 규칙이 템플릿 필터 파일에 남는다. 차이가 새 파일 하나뿐이라 A를 추천한다. 이 선택은 사람이 판단한다.

구현할 때 알아 둘 점:

- 장바구니와 주문은 `* 0.9` 같은 float 곱을 쓰지 말고 정수식 `price * (100 - rate) // 100` 뒤 `- % 10`으로 계산한다(P2). float 곱 `int(3915.0)`이 우연히 맞는 값에 기대면 15%에서 어긋날 수 있다.
- 일반 등급은 식을 거치지 않고 정가를 그대로 쓴다(P1).
- 배너는 `{{ 할인율 }}%`로 설정값을 찍는다. 배너는 골드일 때만 보인다(`header_extra.html:11`).
- `bakery/settings.py:69`의 값은 바꾸지 않는다. 15% 확인은 테스트 안의 `override_settings`로만 한다.
- 금액 표시 형식 「3,910원」과 화면 구성은 그대로 둔다.

## 3. 고치면 어디까지 영향이 가는가

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `catalog/pricing.py`(새) | `shop_views.py:17-19,70,92`, `templatetags/member.py:16-18` | 상세, 장바구니, 주문, 목록의 회원가 |
| `shop_views.py:product_detail` | `catalog/urls.py:10`, `templates/catalog/product_detail.html:9` | 상세 회원가(P2), 일반 정가(P1) |
| `shop_views.py:cart_view` | `catalog/urls.py:12`, `templates/catalog/cart.html:13-20` | 장바구니 단가, 줄 금액, 합계(P2, P3) |
| `shop_views.py:order_create` | `catalog/urls.py:15`, `templates/catalog/order_complete.html:12-19` | 주문 단가, 금액, 합계(P2, P3) |
| `templatetags/member.py:member_price` | `templates/catalog/product_list.html:2,22` | 목록의 골드 회원가 칸(P2), 일반 정가(P1) |
| `context_processors.py:member` | `bakery/settings.py:43`(전 화면), `header_extra.html:6-11`, `product_list.html:14,22`, `product_detail.html:9` | 모든 화면 머리글의 배너(P4), 등급 선택, 장바구니 개수 |
| `header_extra.html` | `templates/base.html:57`(전 화면) | 모든 화면 머리글의 「골드 회원 N% 할인」(P4) |

- 함께 영향받는 화면: 상품 목록의 회원가 칸, 모든 화면의 머리글(픽업 예약 화면 포함). `reservations/`는 `member_tier`, `show_member_price`, `member_price`를 쓰지 않는다(검색으로 확인).
- `notes/keep-2.md`에는 예시 한 줄(일반 등급 정가)만 있다. P2 회원가 계산, P3 줄 금액과 합계, P4 배너 할인율은 3단계에서 ★ 줄로 더해야 한다. 컨텍스트 프로세서를 고칠 때 함께 지나가는 「머리글 등급 선택」과 「장바구니 개수」는 업무 규칙 번호가 없는 새 기능 후보다.
- P2 목록 필터의 버림 경계(예: 정가 2,990 -> 2,690, 5,000 -> 4,500)도 정답 데이터셋으로 지켜야 한다.

## 4. 바꿀 파일과 건드리지 않을 파일

- 바꿀 파일(추천 방법 A): `catalog/pricing.py`(새 파일), `catalog/shop_views.py`, `catalog/templatetags/member.py`, `catalog/context_processors.py`, `templates/partials/header_extra.html`
- 건드리지 않을 파일: `bakery/settings.py`(제약 3), `templates/catalog/cart.html`, `order_complete.html`, `product_detail.html`, `product_list.html`, `templates/base.html`, `catalog/models.py`, `catalog/views.py`, `catalog/urls.py`, `catalog/templatetags/bakery_format.py`, `reservations/`, `bakery/diagnostics.py`, `catalog/seeding.py`, 테스트 도구와 `harness/`의 `.py`

고친 뒤 값이 규칙대로 나오는지는 4단계 검사로 확인한다(아직 실행하지 않았다).
