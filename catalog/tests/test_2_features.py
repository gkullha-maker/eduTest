"""문제 2 회원가: 고치기 전후에 그대로여야 하는 기능(회귀 테스트).

데이터와 정답은 notes/keep-2.md의 정답 데이터셋이고, 정답은 docs/rules-2.md로 계산한 값이다.
화면에 보이는 글자(목록, 상세, 장바구니, 주문 완료, 머리글 배너)로만 확인한다.
장바구니 단가는 지금 규칙과 다른 알려진 버그(C1)라, 규칙값 비교는 test_2_problem.py가 맡는다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier

GOLD_10 = {"basic": 0, "gold": 10}


def won(text):
    return int(text.replace(",", "").replace("원", ""))


class FeatureTests(TestCase):
    def product(self, price, name=None):
        return make_product(name or f"빵{price}", self.category, price=price)

    def setUp(self):
        self.category = make_category("식빵", "bread", 1)

    def order_gold(self, items):
        """골드 등급으로 items([(상품, 수량), ...])를 담아 주문하고 장바구니 화면과 주문 완료 화면을 읽는다."""
        set_tier(self.client, "gold")
        self.client.post("/cart/clear/")
        for product, quantity in items:
            self.client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
        cart = self.client.get("/cart/").content.decode("utf-8")
        order_page = self.client.post("/order/", follow=True).content.decode("utf-8")
        return {
            "cart_rows": {r["slug"]: r for r in _rows(cart, "data-line")},
            "cart_total": _text(cart, "cart-total"),
            "order_rows": {r["slug"]: r for r in _rows(order_page, "data-line")},
            "order_total": _text(order_page, "order-total"),
        }

    # ---- P1 ----

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price_everywhere(self):
        # Given: 정답 데이터셋 한 줄이 한 행(등급, 정가, 수량, 화면마다 보여야 할 값)
        rows = [
            ("일반 4,350원", "basic", 4350, 2,
             {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "order_unit": "4,350원", "banner": ""}),
            ("골드 4,350원", "gold", 4350, 2,
             {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원", "banner": "골드 회원 10% 할인"}),
            ("일반 2,995원 3개", "basic", 2995, 3,
             {"list": "2,995원", "detail": "2,995원", "cart_unit": "2,995원", "cart_line": "8,985원",
              "cart_total": "8,985원", "order_unit": "2,995원", "order_total": "8,985원", "banner": ""}),
        ]
        for label, tier, price, quantity, expected in rows:
            with self.subTest(label):
                product = self.product(price)
                # When: 그 등급으로 목록, 상세, 장바구니, 주문 완료를 연다
                seen = screen_prices(self.client, product.slug, quantity=quantity, tier=tier)
                # Then: 화면에 보이는 금액과 배너
                for screen, value in expected.items():
                    self.assertEqual(value, seen[screen], f"{label}: {screen} 화면이 {value}이어야 하는데 {seen[screen]}")

    # ---- P2 ----

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_drops_under_ten_won(self):
        # Given: 할인율 10%, 정답 데이터셋의 정가마다 상품 하나 (4,350원은 버릴 끝자리가 있고 5,000원은 없다)
        rows = [(4350, "3,910원"), (5000, "4,500원")]
        with override_settings(MEMBER_DISCOUNT_RATES=GOLD_10):
            for price, expected in rows:
                with self.subTest(price=price):
                    product = self.product(price)
                    # When: 골드 등급으로 목록, 상세를 열고 주문한다
                    seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")
                    # Then: 목록, 상세, 주문 단가에 보이는 회원가
                    for screen in ("list", "detail", "order_unit"):
                        self.assertEqual(expected, seen[screen], f"정가 {price:,}원 {screen} 화면이 {expected}이어야 하는데 {seen[screen]}")

    # ---- P3 ----

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_is_unit_times_quantity_and_total_is_sum(self):
        # Given: 정답 데이터셋 한 줄이 한 행(담을 정가와 수량, 주문 줄 금액, 주문 금액)
        rows = [
            ("3,910원 2개", [(4350, 2)], ["7,820원"], "7,820원"),
            ("3,910원 2개 + 4,500원 1개", [(4350, 2), (5000, 1)], ["7,820원", "4,500원"], "12,320원"),
        ]
        for label, items, expected_lines, expected_total in rows:
            with self.subTest(label):
                products = [(self.product(price), quantity) for price, quantity in items]
                # When: 골드 등급으로 담아 장바구니를 읽고 주문한다
                seen = self.order_gold(products)
                # Then: 주문 완료의 줄 금액과 주문 금액은 규칙으로 계산한 값
                for (product, _), expected in zip(products, expected_lines):
                    actual = seen["order_rows"][product.slug]["line_total"]
                    self.assertEqual(expected, actual, f"{label}: 주문 줄 금액이 {expected}이어야 하는데 {actual}")
                self.assertEqual(expected_total, seen["order_total"], f"{label}: 주문 금액이 {expected_total}이어야 하는데 {seen['order_total']}")
                # Then: 장바구니는 화면에 보인 단가 x 수량 = 줄 금액, 줄 금액의 합 = 합계
                line_sum = 0
                for product, quantity in products:
                    row = seen["cart_rows"][product.slug]
                    self.assertEqual(won(row["unit_price"]) * quantity, won(row["line_total"]),
                                     f"{label}: 장바구니 단가 {row['unit_price']} x {quantity}개 = 줄 금액 {row['line_total']}이어야 한다")
                    line_sum += won(row["line_total"])
                self.assertEqual(line_sum, won(seen["cart_total"]), f"{label}: 장바구니 줄 금액의 합 {line_sum:,}원 = 합계 {seen['cart_total']}이어야 한다")

    # ---- P4 ----

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate_matches_applied_rate(self):
        # Given: 할인율 10%인 골드 등급, 정가 4,350원 상품
        product = self.product(4350)
        with override_settings(MEMBER_DISCOUNT_RATES=GOLD_10):
            # When: 골드 등급으로 상세를 연다
            seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")
        # Then: 머리글 배너가 10%를 적는다
        self.assertEqual("골드 회원 10% 할인", seen["banner"], f"할인율 10%일 때 배너가 「골드 회원 10% 할인」이어야 하는데 「{seen['banner']}」")
