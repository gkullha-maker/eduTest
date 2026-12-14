# 문제 2 코드 리뷰

결론: 필수 수정은 없다. 바꾼 파일은 「바꿀 파일」 5개와 같고, 회귀 4개와 재현 3개가 통과한다. 완료 조건과 제약 사항도 지켰다.

## 확인한 결과

1. 범위 - 지켰다
   - 바뀐 파일은 `catalog/context_processors.py`, `catalog/shop_views.py`, `catalog/templatetags/member.py`, `templates/partials/header_extra.html`와 새 파일 `catalog/pricing.py`다. 검증 기준 「바꿀 파일」 5개와 같다.
   - `bakery/settings.py`는 바뀌지 않았다(제약 3). 할인율은 `MEMBER_DISCOUNT_RATES = {"basic": 0, "gold": 10}` 그대로다.
   - 검사 출력: `[범위] 통과 - baseline-2 뒤 바꿀 파일 5개 중 5개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로`
2. 기능 유지 - 지켰다
   - 검사 출력: `[회귀 테스트] 4개 중 4개 통과` (P1~P4 모두 통과), `[영향 범위] ... 테스트가 없는 기능 0개`
   - `check.py all`: 문제 1은 회귀 8개 중 8개, 재현 1개 중 1개. 문제 2는 회귀 4개 중 4개, 재현 3개 중 3개, 그 밖 3개 중 3개. 문제 3은 회귀 7개 중 7개, 재현 2개 중 0개(아직 고치지 않은 문제라 정상).
   - 바꾼 줄을 읽어 본 결과 표에 없는 기능에 영향을 주는 곳은 없다. 컨텍스트 프로세서는 `discount_rate` 키만 더했고, 뷰와 템플릿 필터는 같은 `pricing.member_price`를 부른다. 일반 등급은 할인율이 0이라 정가를 그대로 돌려준다(P1). 금액 표시 형식과 화면 구성은 그대로다(제약 4).
3. 요청 완료 - 채웠다
   - 모든 화면의 금액이 같다. C1 통과(장바구니 단가 3,910원 = 상세 회원가 3,910원). 측정 비교: 장바구니 단가 3,920원 -> 3,910원, 합계 7,840원 -> 7,820원.
   - 설정 한 곳만 바꾸면 다섯 화면이 따라간다. G1 통과(설정 반영 화면 5/5), G2 통과(설정 참조 1곳 `catalog/pricing.py:8`, 하드코딩 0곳). 15%로 바꿀 곳은 4곳에서 1곳이 되었다.
   - 제약 1, 2를 지켰다. 뷰와 템플릿에서 `0.9`, `10%`, 끝자리 버림 식이 사라졌고 버림 식은 `pricing.py` 한 곳에만 있다. 배너는 `{{ discount_rate }}%`로 설정값을 찍는다(`templates/partials/header_extra.html:11`).
   - 고친 코드는 테스트 데이터의 값에 맞춘 분기나 상수 없이 규칙대로 계산하는 일반적인 코드다(`catalog/pricing.py:13-22`). 장바구니의 float 곱 `* 0.9` 반올림을 정수식으로 바꿨다.

## 지적

| 구분 | 파일:줄 | 지적 | 고칠 방법 |
|---|---|---|---|
| 필수 수정 | 없음 | 없음 | 없음 |
| 참고 | `catalog/pricing.py:11` | `MEMBER_DISCOUNT_RATES[tier]`는 등급이 `basic`, `gold` 밖의 값이면 KeyError가 난다. 이전 코드(상세, 목록 필터)도 같았고, 등급은 `set_tier`의 `TIERS` 검사를 거쳐 세션에 들어가므로 지금은 문제가 없다. | 고치지 않아도 된다. 등급이 늘어나면 `.get(tier, 0)`을 검토한다. |
| 참고 | 검사 출력의 `[알림]` | after 측정이 커밋하지 않은 상태(`baseline-2-dirty`)에서 나왔다. 비교는 유효하다. | 커밋한 뒤 after만 다시 측정하면 기록이 깔끔하다. |

추측으로 남긴 것은 없고, 위 결과는 모두 검사 출력과 diff에서 직접 확인했다.

## 두 번째 리뷰 (requesting-code-review, `baseline-2`와 `fixed-2` 사이)

결론: 필수 수정 없음. 문제 2 수정(커밋 `78b1a4f` 하나)은 규칙 P1~P4와 제약 1~4를 지키고, 바꾼 앱 파일이 「바꿀 파일」 5개 안에만 있다.

확인한 것:
- 범위: `git diff --stat baseline-2 fixed-2`의 앱 파일은 `catalog/pricing.py`(새 파일), `catalog/shop_views.py`, `catalog/templatetags/member.py`, `catalog/context_processors.py`, `templates/partials/header_extra.html` 5개다. 나머지는 `notes/FEATURE_MAP.md`와 `notes/review-2.md`뿐이다. 테스트, harness, seed, diagnostics, `bakery/settings.py`, `reservations/`는 건드리지 않았다.
- 쓰지 않게 된 import(`Decimal`, `ROUND_HALF_UP`, `settings`)는 함께 지웠다.
- 제약 1, 2: `MEMBER_DISCOUNT_RATES` 참조는 `pricing.py:8` 한 곳이다. 끝자리 처리 식은 `pricing.py:19` 한 곳이다. 앱 코드를 `0.9`, `10%`로 검색해도 `pricing.py`와 `settings.py` 밖에서는 걸리지 않는다.
- P1: 할인율이 0이면 정가를 그대로 돌려주므로 10의 배수가 아닌 정가도 깎이지 않는다. 15%일 때는 4,350 x 85 // 100 = 3,697에서 10원 미만을 버려 3,690원이고, 배너는 「골드 회원 15% 할인」이다.
- 영향 범위: 컨텍스트 프로세서가 모든 화면에서 `discount_rate`를 읽기만 하고, 헤더 변경은 배너 문구 한 줄뿐이라 문제 3의 픽업 예약 화면에 영향이 없다.
- 직접 돌린 결과: `check.py 2`는 회귀 4개 중 4개, 재현 3개 중 3개, 그 밖 3개 중 3개 통과, `manage.py test` 47개 OK, `manage.py check` 이상 없음.

| 구분 | 파일:줄 | 지적 | 고칠 방법 |
|---|---|---|---|
| 필수 수정 | 없음 | 없음 | 없음 |
| 참고 | `catalog/pricing.py:17` | 설정이 `basic`을 0이 아닌 값으로 바꾸면 일반 등급도 깎인다. 코드는 설정을 따르는 것이 맞고, 제약 3에 따라 설정값은 운영팀이 정한다. 지금 설정은 `{"basic": 0, "gold": 10}`이라 문제 없다. | 고칠 필요 없음. 알아 두기만 하면 된다. |
| 참고 | `catalog/pricing.py:18-19` | 할인율이 정수가 아니면(예: 12.5) float 계산과 `%`가 섞인다. 규칙 문서는 정수 %만 전제한다. | 정수 % 전제를 설정 주석이나 문서에 적어 두면 된다. 코드는 그대로 둔다. |
| 참고 | `catalog/context_processors.py:15` | 컨텍스트 키 `discount_rate`는 일반적인 이름이다. 지금 같은 이름을 쓰는 다른 템플릿 변수는 없다. | 고칠 필요 없음. |
| 참고 | `catalog/context_processors.py:1-4`, `catalog/shop_views.py:17` | 필터 이름 `member_price`와 뷰 컨텍스트 키 `member_price`가 같은 이름이지만 서로 다른 곳이라 충돌하지 않는다. | 고칠 필요 없음. |

리뷰어가 직접 확인하지 못한 것: 10의 배수가 아닌 정가에서 일반 등급이 깎이지 않는 경우를 P1 테스트가 몇 개의 정가로 확인하는지(테스트 파일을 열어 보지 않았다, 추측).
