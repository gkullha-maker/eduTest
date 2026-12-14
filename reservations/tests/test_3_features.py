"""문제 3 픽업 예약: 고치기 전후에 그대로여야 하는 기능(회귀 테스트).

데이터와 정답은 notes/keep-3.md의 정답 데이터셋이고, 정답은 docs/rules-3.md로 계산한 값이다.
지금 시각은 2026-12-01(화) 14:00 서울 시각으로 고정하고(테스트 안에서만), 본점은 08:00~20:00에 월요일 휴무다.
픽업 날짜는 화~토요일로 잡는다. 월요일과 일요일은 휴무 요일 판단이 틀린 알려진 버그(C1)라 test_3_problem.py가 맡는다.
하루 한도는 같은 시각으로 묻는다. 시각이 다른 예약의 합계는 알려진 버그(C2)라 test_3_problem.py가 맡는다.
화면에 보이는 결과 문구와 저장된 예약, 알림 수로만 확인한다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
DONE = r"^예약 완료: 확인 번호 P\d{5}$"
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_LIMIT_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class FeatureTests(TestCase):
    def setUp(self):
        # Given: 본점(08:00~20:00, 월요일 휴무)과 호두 깜빠뉴
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("식빵", "bread", 1), slug=SLUG)

    def set_limit(self, limit):
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=limit)

    def seed_reservation(self, pickup, quantity):
        """그날 이미 있는 예약 하나(규칙 판단 전에 저장돼 있던 것)."""
        Reservation.objects.create(store=self.store, product=self.product, quantity=quantity, pickup_at=at(pickup), created_at=at(NOW))

    def check_outcome(self, label, result, before, expected):
        """expected가 None이면 예약 완료와 저장 1건 + 알림 1건, 문구면 그 안내와 저장 0건."""
        after = saved_counts()
        if expected is None:
            self.assertTrue(result["ok"], f"{label}: 예약 완료여야 하는데 「{result['message']}」")
            self.assertRegex(result["message"], DONE, f"{label}: 「예약 완료: 확인 번호 P00001」 꼴이어야 하는데 「{result['message']}」")
            self.assertEqual(before["reservations"] + 1, after["reservations"], f"{label}: 예약이 {before['reservations'] + 1}건이어야 하는데 {after['reservations']}건")
            self.assertEqual(before["notifications"] + 1, after["notifications"], f"{label}: 알림이 {before['notifications'] + 1}건이어야 하는데 {after['notifications']}건")
        else:
            self.assertEqual(expected, result["message"], f"{label}: 안내가 「{expected}」이어야 하는데 「{result['message']}」")
            self.assertEqual(before, after, f"{label}: 거절이면 저장이 그대로 예약 {before['reservations']}건, 알림 {before['notifications']}건이어야 하는데 예약 {after['reservations']}건, 알림 {after['notifications']}건")

    # ---- OK ----

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_saved_with_one_notification(self):
        # Given: 정답 데이터셋 한 줄이 한 행(라벨, 수량, 날짜, 시각, 기대 안내)
        rows = [("수요일 11:00, 2개", 2, "2026-12-02", "11:00", None)]
        for label, quantity, date, time, expected in rows:
            with self.subTest(label):
                before = saved_counts()
                # When: 지금 14:00에 그 예약을 접수한다
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, quantity, date, time)
                # Then: 예약 완료 문구와 예약 1건, 알림 1건
                self.check_outcome(label, result, before, expected)

    # ---- RP2 ----

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_hours_until_30_min_before_close(self):
        # Given: 정답 데이터셋(시각마다 한 행). 08:00과 19:30은 받는 값, 07:59와 19:31은 한 칸 넘은 값
        rows = [
            ("19:30", "19:30", None),
            ("19:31", "19:31", MSG_HOURS),
            ("08:00", "08:00", None),
            ("07:59", "07:59", MSG_HOURS),
        ]
        for label, time, expected in rows:
            with self.subTest(label):
                before = saved_counts()
                # When: 수요일(12-02) 그 시각에 2개를 접수한다
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, 2, "2026-12-02", time)
                # Then: 받거나 영업시간 안내
                self.check_outcome(label, result, before, expected)

    # ---- RP3 ----

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_after_now(self):
        # Given: 지금이 14:00일 때 정확히 2시간 뒤 16:00은 받는 값, 15:59는 한 칸 넘은 값
        rows = [
            ("16:00", "16:00", None),
            ("15:59", "15:59", MSG_LEAD),
        ]
        for label, time, expected in rows:
            with self.subTest(label):
                before = saved_counts()
                # When: 오늘(12-01 화요일) 그 시각에 2개를 접수한다
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, 2, "2026-12-01", time)
                # Then: 받거나 2시간 안내
                self.check_outcome(label, result, before, expected)

    # ---- RP4 ----

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        # Given: 오늘 12-01 기준 7일째는 12-08(화), 8일째는 12-09(수). 둘 다 휴무 요일이 아니다
        rows = [
            ("7일째 12-08", "2026-12-08", None),
            ("8일째 12-09", "2026-12-09", MSG_DAYS),
        ]
        for label, date, expected in rows:
            with self.subTest(label):
                before = saved_counts()
                # When: 그 날짜 11:00에 2개를 접수한다
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, 2, date, "11:00")
                # Then: 받거나 7일 안내
                self.check_outcome(label, result, before, expected)

    # ---- RP5 ----

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        # Given: 1개와 10개는 받는 값, 0개와 11개는 한 칸 넘은 값 (한도 20개라 1 + 10 = 11개는 한도 안)
        rows = [
            ("1개", 1, None),
            ("10개", 10, None),
            ("0개", 0, MSG_QUANTITY),
            ("11개", 11, MSG_QUANTITY),
        ]
        for label, quantity, expected in rows:
            with self.subTest(label):
                before = saved_counts()
                # When: 수요일(12-02) 11:00에 그 수량을 접수한다
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "11:00")
                # Then: 받거나 수량 안내
                self.check_outcome(label, result, before, expected)

    # ---- RP6 ----

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_daily_limit_shows_remaining(self):
        # Given: 한도 12개. 행마다 다른 날짜의 11:00에 이미 10개가 있다 (행끼리 섞이지 않게 날짜를 나눈다)
        self.set_limit(12)
        rows = [
            ("10개가 있을 때 2개 (딱 한도)", "2026-12-02", 2, None),
            ("10개가 있을 때 3개 (한 개 넘음)", "2026-12-03", 3, MSG_LIMIT_2),
        ]
        for label, date, quantity, expected in rows:
            with self.subTest(label):
                self.seed_reservation(f"{date} 11:00", 10)
                before = saved_counts()
                # When: 같은 날 같은 시각 11:00에 그 수량을 접수한다
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, quantity, date, "11:00")
                # Then: 딱 채우면 받고, 넘으면 「남은 수량 2개」 안내
                self.check_outcome(label, result, before, expected)

    # ---- PRIO ----

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_first_violated_rule_message_only(self):
        # Given: 한도 12개. 수량 -> 날짜 범위 -> 영업시간 -> 2시간 -> 한도 순서(제약 1)를 인접한 규칙끼리 하나씩 묻는다
        # 행: (라벨, 수량, 날짜, 시각, 그날 이미 있는 예약 (시각, 수량) 또는 None, 기대 안내)
        # 휴무(RP1)와 영업시간(RP2) 사이는 휴무 판단이 틀린 알려진 버그(C1)라 여기서 묻지 않는다
        self.set_limit(12)
        rows = [
            ("수량 11개 + 8일째 + 07:59 -> 수량", 11, "2026-12-09", "07:59", None, MSG_QUANTITY),
            ("8일째 + 07:59 -> 날짜 범위", 2, "2026-12-09", "07:59", None, MSG_DAYS),
            ("13일째 월요일 -> 날짜 범위", 2, "2026-12-14", "11:00", None, MSG_DAYS),
            ("오늘 07:59 (영업시간 밖 + 2시간 안) -> 영업시간", 2, "2026-12-01", "07:59", None, MSG_HOURS),
            ("오늘 15:30에 10개가 있고 3개 (2시간 안 + 한도 넘음) -> 2시간", 3, "2026-12-01", "15:30", ("15:30", 10), MSG_LEAD),
        ]
        for label, quantity, date, time, existing, expected in rows:
            with self.subTest(label):
                if existing:
                    self.seed_reservation(f"{date} {existing[0]}", existing[1])
                before = saved_counts()
                # When: 그 입력을 접수한다
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, quantity, date, time)
                # Then: 처음 걸린 규칙의 안내 하나만 보이고 저장은 없다
                self.check_outcome(label, result, before, expected)
