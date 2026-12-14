# 문제 3 원인 분석 - 받으면 안 되는 픽업 예약이 들어온다

코드는 고치지 않았다. 읽은 코드와 `harness/CONTRACT-3.md` 「재현」 표만 근거로 썼다. 값은 코드를 읽고 계산한 것이고, 이 분석 단계에서 코드를 돌려 확인하지는 않았다.

## 1. 왜 그런가

요청 주소에서 코드를 따라간 순서:

1. `bakery/urls.py` `reservations/` -> `reservations/urls.py:8` `new/` -> `views.reservation_new`
2. `reservations/views.py:30-35` 입력 해석(매장, 상품, 수량, 날짜, 시각)
3. `views.py:41-43` `now = timezone.localtime()`, `pickup_at = make_aware(combine(pickup_date, pickup_time))`, `setting = store.pickup_setting`
4. `views.py:47-70` 규칙 판단. `if / elif / else` 사슬이 곧 메시지 우선순위다: 수량(47), 날짜 범위(49), 휴무(51), 영업시간(58), 2시간(60), 한도(63-70)
5. `views.py:72-75` 안내가 있으면 거절하고 저장하지 않는다. `views.py:78-83` 없으면 예약 1건과 알림 1건을 저장한다.

### 원인 1: 휴무 요일 비교의 기준이 어긋난다

- `views.py:51`: `int(pickup_date.strftime("%w")) == setting.closed_weekday`
- `%w`는 일요일 = 0, 월요일 = 1, ..., 토요일 = 6이다. `closed_weekday`는 월요일 = 0, ..., 일요일 = 6이다(`reservations/models.py:14`).
- 본점의 `closed_weekday` = 0(월요일 휴무)이면 `%w` = 0인 날, 즉 일요일이 휴무로 걸리고, 월요일(`%w` = 1)은 걸리지 않는다.
- 안내 문구는 `views.py:52`가 `WEEKDAYS[setting.closed_weekday]` = 「월」로 만든다(`WEEKDAYS = "월화수목금토일"`, `views.py:15`). 그래서 일요일을 골라도 「선택한 날(월요일)은 본점 휴무일입니다.」가 나온다.

### 원인 2: 하루 한도 합계가 같은 시각만 더한다

- `views.py:65-68`: `Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at).aggregate(total=Sum("quantity"))`
- `pickup_at=pickup_at`는 날짜와 시각이 모두 같은 예약만 더한다. 규칙 RP6은 같은 날의 합계다.
- 11:00에 10개가 있고 12:00에 요청하면 12:00 예약은 0건이라 `already` = 0이다. `views.py:69`의 `0 + 10 > 12`는 거짓이라 받아지고, 하루 합계는 20개가 된다.
- 화면 아래 「예약 현황」 표를 만드는 `reservations/status.py:25-36`은 서울 시각 날짜로 묶어 더한다. 그래서 표에는 20 / 12 「한도 초과」가 나타난다(예약 판단 코드와 표 코드가 서로 다르게 센다).

### 결과 대조

| 경우 | 코드가 계산하는 값 | 화면 결과 | 재현 표와 |
|---|---|---|---|
| 월요일 12-07 11:00, 2개 | `%w` = 1, `closed_weekday` = 0, 같지 않음 -> 휴무 아님 -> 영업시간, 2시간 통과 -> `already` = 0, 0 + 2 <= 12 -> 저장 | 「예약 완료: 확인 번호 P00001」 | 같다 |
| 일요일 12-06 11:00, 2개 | `%w` = 0 == 0 -> `WEEKDAYS[0]` | 「선택한 날(월요일)은 본점 휴무일입니다.」 | 같다 |
| 12-02 11:00에 10개 있고 12:00에 3개 | `already` = 0(시각이 다름), 0 + 3 <= 12 -> 저장 | 「예약 완료: 확인 번호 P00002」 | 같다 |
| 같은 상황에서 12:00에 2개 | 0 + 2 <= 12 -> 저장(규칙으로도 10 + 2 = 12라 받음) | 예약 완료 | 같다 |
| 12-03 11:00에 10개 있고 12-02 12:00에 10개 | `already` = 0 -> 저장(다른 날이라 규칙으로도 받음) | 예약 완료 | 같다 |

요청의 세 결과(월요일 받아짐, 일요일 거절, 한도 12개 상품 20개 받아짐)와 재현 표 5개 경우가 모두 이 두 줄로 나온다. RP2~RP5 코드(`views.py:47,49,58,60`)는 규칙 표와 일치한다(코드를 읽고 비교한 결과다).

## 2. 한 원인인가, 둘인가

별개 원인 둘이다.

- 서로 다른 입력을 본다. 원인 1은 날짜의 요일(`pickup_date`)과 `closed_weekday`를, 원인 2는 같은 매장과 상품의 저장된 예약 합계(`pickup_at` 필터)를 본다. 공유하는 값이 없다.
- 한 곳을 고쳐도 다른 쪽은 그대로다. `weekday()`로만 바꾸면 월요일과 일요일은 규칙대로 되지만 12:00 3개는 여전히 받아진다. 한도 필터만 날짜 범위로 바꾸면 12:00 3개는 거절되지만 월요일과 일요일은 그대로다.
- 같은 함수 안에 있어 고칠 파일은 1개(`reservations/views.py`)다. 줄은 둘이다.

## 3. 어떻게 고칠까 - 두 방법 비교

공통 제약: RP2~RP5, 안내 문구와 우선순위(제약 1), 예약 저장과 매장 알림(제약 2), 문구와 숫자(제약 3)는 그대로다. 상품 목록과 회원가(`catalog/` 전체)는 건드리지 않는다.

| 구분 | 방법 A: 뷰의 두 줄만 고친다 | 방법 B: 규칙 판단을 새 모듈이나 모델 메서드로 빼고 뷰가 부른다 |
|---|---|---|
| 내용 | 51행은 `pickup_date.weekday() == setting.closed_weekday`로 바꾼다. 65-68행은 `pickup_at` 같음 조건을 서울 시각 그날 00:00 이상, 다음 날 00:00 미만 범위로 바꾼다 | `reservations/rules.py`(새 파일) 등에 휴무와 합계 계산을 만들어 뷰가 호출한다 |
| 바꾸는 파일 | 1개: `reservations/views.py` | 2~3개: `views.py`와 새 모듈(또는 `models.py`) |
| 값이 그대로일 위험 | 낮다. `if / elif` 사슬과 문구는 그대로다 | 사슬을 풀어 옮기면 우선순위(제약 1)가 바뀔 위험이 있다 |
| 다른 화면 영향 | 없다 | 없다 |

추천: 방법 A. 파일이 더 적고 화면 값이 그대로일 위험이 작다.

구현할 때 알아 둘 점:

- 그날 범위는 서울 시각 기준이어야 한다. UTC 날짜로 거르면 08:00 서울 예약이 전날로 잡힌다(`status.py:19-20` 주석도 같은 이유). 범위는 `timezone.make_aware(datetime.datetime.combine(pickup_date, datetime.time.min))` 이상, 하루 뒤 미만으로 둔다.
- 휴무 문구의 `WEEKDAYS[setting.closed_weekday]`(0 = 월)는 그대로 두면 맞다. 비교만 `weekday()`(월 = 0)로 바꾼다.
- 사슬 순서(수량, 날짜 범위, 휴무, 영업시간, 2시간, 한도)와 `already + quantity > daily_limit`, 「남은 수량」 문구는 바꾸지 않는다.
- 재현 5개 경우가 아니라 어떤 날짜, 시각, 수량에도 맞는 일반 코드여야 한다.

## 4. 고치면 어디까지 영향이 가는가

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `views.py:51` 휴무 비교 | `views.py:51,52`가 같은 `closed_weekday`를 쓴다. `models.py:14,18`(정의와 라벨), `seeding.py:34`(데이터), `tests/flow.py`(테스트 도구)는 읽기와 만들기만 한다 | 휴무 요일 판단(C1), 우선순위(PRIO) |
| `views.py:65-68` 같은 날 합계 | 결과를 쓰는 곳은 `views.py:69,70`뿐이다. `status.py:25-36`은 따로 센다 | 한도 판단(C2, RP6), 저장과 알림(OK) |

- `reservation_new`의 연결은 `reservations/urls.py:8` 하나뿐이고, `templates/partials/nav_extra.html:2`는 링크만 건다.
- 함께 영향받는 화면: 없다. 같은 화면 아래 「예약 현황」 표(`status.py:daily_status`, `templates/reservations/_status.html`)는 저장된 예약을 더하는 별도 코드라 계산은 바뀌지 않는다. 다만 월요일 예약이 저장되지 않고 한도 초과 예약이 막히므로 표의 행 내용은 달라질 수 있다.

### 지킬 기능 후보

| 기능 | `notes/keep-3.md`에 있나 |
|---|---|
| 규칙을 모두 지킨 예약은 받고 예약 1건과 알림 1건을 저장한다 (OK) | 없다(영향 범위에는 있다) |
| 휴무 요일에는 거절하고 휴무가 아닌 요일은 받는다 (C1) | 없다(재현 테스트 표에는 있다) |
| 같은 날 합계로 한도를 넘으면 남은 수량을 안내하고 거절한다 (C2, RP6) | 없다(재현 테스트 표와 지킬 기능 표에는 있다) |
| 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) | 없다 |
| 「예약 현황」 표의 날짜별 합계와 한도 초과 표시 | 없다. 코드가 바뀌지 않아 영향 없음(보고만) |

체크리스트에는 예시 한 줄(영업시간)만 있어 OK, C1, C2, PRIO를 테스트로 지킬 대상으로 더해야 한다.

## 5. 바꿀 파일과 건드리지 않을 파일

- 바꿀 파일(추천 방법 A): `reservations/views.py`
- 건드리지 않을 파일: `reservations/models.py`, `reservations/status.py`, `reservations/urls.py`, `reservations/seeding.py`, `templates/reservations/new.html`, `done.html`, `_status.html`, `bakery/settings.py`, `bakery/diagnostics.py`, `catalog/` 전체, `harness/`의 `.py`, 테스트 도구
- 하네스 쪽 근거(읽기만): `harness/problems/p3_pickup.py:15`의 `APP_CODE = ["reservations/views.py"]`가 이 범위와 일치한다.

고친 뒤 실제로 규칙대로 되는지는 4단계 검사로 확인한다(아직 실행하지 않았다).
