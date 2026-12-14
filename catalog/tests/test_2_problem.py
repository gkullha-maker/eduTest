"""문제 2 회원가: 문제를 재현하는 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤에 통과해야 한다."""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class ProblemTests(TestCase):
    def setUp(self):
        # Given: 호두 깜빠뉴(정가 4,350원)
        self.product = make_product("호두 깜빠뉴", make_category("식빵", "bread", 1), price=4350)

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail_price(self):
        # When: 골드 등급으로 2개를 담아 상세, 장바구니, 주문 완료를 따라 한다
        seen = screen_prices(self.client, self.product.slug, quantity=2, tier="gold")
        # Then: 장바구니 단가 = 상세 회원가, 장바구니 합계 = 주문 금액
        self.assertEqual(seen["detail"], seen["cart_unit"], f"상세 회원가 {seen['detail']} = 장바구니 단가 {seen['cart_unit']}이어야 한다")
        self.assertEqual(seen["order_total"], seen["cart_total"], f"주문 금액 {seen['order_total']} = 장바구니 합계 {seen['cart_total']}이어야 한다")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_setting_change_reaches_all_five_screens(self):
        # When: 테스트 안에서만 골드 할인율을 15%로 덮어쓰고 같은 흐름을 따라 한다
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            report = follow_report(screen_prices(self.client, self.product.slug, quantity=2, tier="gold"))
        # Then: 다섯 곳이 모두 15% 값(3,690원, 「골드 회원 15% 할인」)을 따른다
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(len(report), following, describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_read_from_setting_once_and_no_literals(self):
        # When: 앱 코드를 읽는다
        found = source_report()
        # Then: 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual(1, len(found["setting_reads"]), f"설정 참조가 1곳이어야 하는데 {len(found['setting_reads'])}곳: {found['setting_reads']}")
        self.assertEqual([], found["literals"], f"하드코딩이 0곳이어야 하는데 {len(found['literals'])}곳: {found['literals']}")
