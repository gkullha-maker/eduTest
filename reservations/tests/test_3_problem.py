"""문제 3 픽업 예약: 문제를 재현하는 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤에 통과해야 한다.

지금 시각은 2026-12-01(화) 14:00 서울 시각으로 고정한다(테스트 안에서만). 정답은 docs/rules-3.md의 결정 테이블(E2, E3, E8, E9)로 계산한 값이다.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
DONE = r"^예약 완료: 확인 번호 P\d{5}$"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_LIMIT_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class ProblemTests(TestCase):
    def setUp(self):
        # Given: 본점(08:00~20:00, 월요일 휴무)과 호두 깜빠뉴
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("식빵", "bread", 1), slug=SLUG)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_rejected_and_other_weekday_accepted(self):
        # Given: 정답 데이터셋. 12-07은 월요일(휴무), 12-06은 일요일(휴무 아님)
        rows = [
            ("월요일 12-07 11:00, 2개", "2026-12-07", MSG_CLOSED),
            ("일요일 12-06 11:00, 2개", "2026-12-06", None),
        ]
        for label, date, expected in rows:
            with self.subTest(label):
                before = saved_counts()
                # When: 지금 14:00에 그 날짜 11:00에 2개를 접수한다
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, 2, date, "11:00")
                after = saved_counts()
                # Then: 월요일은 휴무 안내와 저장 0건, 일요일은 예약 완료와 예약 1건 + 알림 1건
                if expected is None:
                    self.assertTrue(re.match(DONE, result["message"]), f"{label}: 예약 완료여야 하는데 「{result['message']}」")
                    self.assertEqual(before["reservations"] + 1, after["reservations"], f"{label}: 예약이 {before['reservations'] + 1}건이어야 하는데 {after['reservations']}건")
                    self.assertEqual(before["notifications"] + 1, after["notifications"], f"{label}: 알림이 {before['notifications'] + 1}건이어야 하는데 {after['notifications']}건")
                else:
                    self.assertEqual(expected, result["message"], f"{label}: 안내가 「{expected}」이어야 하는데 「{result['message']}」")
                    self.assertEqual(before, after, f"{label}: 거절이면 저장이 예약 {before['reservations']}건, 알림 {before['notifications']}건 그대로여야 하는데 예약 {after['reservations']}건, 알림 {after['notifications']}건")

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_all_times_of_the_day(self):
        # Given: 한도 12개. 행마다 날짜를 나눈다. 앞 두 행은 같은 날 11:00에 10개, 세 번째 행은 다른 날(12-04) 11:00에 10개
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        # 행: (라벨, 이미 있는 예약 날짜, 접수 날짜, 수량, 기대 안내). 세 번째 행은 다른 날 예약을 세지 않는 쪽을 지킨다
        rows = [
            ("11:00에 10개가 있을 때 12:00에 3개", "2026-12-02", "2026-12-02", 3, MSG_LIMIT_2),
            ("11:00에 10개가 있을 때 12:00에 2개", "2026-12-03", "2026-12-03", 2, None),
            ("다른 날 11:00에 10개가 있을 때 12:00에 10개", "2026-12-04", "2026-12-05", 10, None),
        ]
        for label, existing_date, date, quantity, expected in rows:
            with self.subTest(label):
                Reservation.objects.create(store=self.store, product=self.product, quantity=10, pickup_at=at(f"{existing_date} 11:00"), created_at=at(NOW))
                before = saved_counts()
                # When: 접수 날짜 12:00에 그 수량을 접수한다
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, quantity, date, "12:00")
                after = saved_counts()
                # Then: 3개는 「남은 수량 2개」 안내와 저장 0건, 2개와 다른 날은 예약 완료와 예약 1건 + 알림 1건
                if expected is None:
                    self.assertTrue(re.match(DONE, result["message"]), f"{label}: 예약 완료여야 하는데 「{result['message']}」")
                    self.assertEqual(before["reservations"] + 1, after["reservations"], f"{label}: 예약이 {before['reservations'] + 1}건이어야 하는데 {after['reservations']}건")
                    self.assertEqual(before["notifications"] + 1, after["notifications"], f"{label}: 알림이 {before['notifications'] + 1}건이어야 하는데 {after['notifications']}건")
                else:
                    self.assertEqual(expected, result["message"], f"{label}: 안내가 「{expected}」이어야 하는데 「{result['message']}」")
                    self.assertEqual(before, after, f"{label}: 거절이면 저장이 예약 {before['reservations']}건, 알림 {before['notifications']}건 그대로여야 하는데 예약 {after['reservations']}건, 알림 {after['notifications']}건")
