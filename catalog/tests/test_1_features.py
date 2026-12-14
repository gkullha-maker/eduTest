"""문제 1 상품 목록: 고치기 전후에 그대로여야 하는 기능(회귀 테스트).

데이터와 정답은 notes/keep-1.md의 정답 데이터셋이고, 정답은 docs/rules-1.md로 계산한 값이다.
화면에 보이는 글자(목록 표, 상세의 리뷰 머리)와 저장된 데이터로만 확인한다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

LIST = "/products/"
RATING_HEAD = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)
PRODUCT_NAME = re.compile(r'<h1 id="product-name">(.*?)</h1>', re.S)


class FeatureTests(TestCase):
    def rows(self, url=LIST):
        return read_rows(self.client.get(url).content)

    def cell(self, name, col, url=LIST):
        return by_name(self.rows(url))[name][col]

    def detail_rating(self, slug):
        html = self.client.get(f"/products/{slug}/").content.decode("utf-8")
        return " ".join(RATING_HEAD.search(html).group(1).split())

    # ---- R1 ----

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_listed(self):
        cake = make_category("케이크", "cake", 1)
        for name in ["가 케이크", "나 케이크", "다 케이크"]:
            make_product(name, cake)
        make_product("중지 케이크", cake, is_active=False)
        self.assertEqual(names(self.rows()), ["가 케이크", "나 케이크", "다 케이크"], "판매 중 3개 + 판매 중지 1개 → 3줄이어야 한다")

    # 판매 중인 상품만 목록에 보인다
    def test_r1_no_active_products_shows_empty_message(self):
        cake = make_category("케이크", "cake", 1)
        make_product("중지 케이크", cake, is_active=False)
        response = self.client.get(LIST)
        self.assertEqual(read_rows(response.content), [], "판매 중 0개 + 판매 중지 1개 → 0줄이어야 한다")
        self.assertContains(response, "판매 중인 상품이 없습니다.")

    # ---- R2 ----

    def _two_categories(self):
        # 일부러 순서가 뒤인 종류(식빵)를 먼저 만든다: 만든 순서가 정렬 결과를 만들어 주지 않게
        bread = make_category("식빵", "bread", 2)
        cake = make_category("케이크", "cake", 1)
        return cake, bread

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name_order(self):
        cake, bread = self._two_categories()
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "우유 식빵"])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_beats_name_order(self):
        cake, bread = self._two_categories()
        make_product("가나 식빵", bread)
        make_product("호두 롤", cake)
        self.assertEqual(names(self.rows()), ["호두 롤", "가나 식빵"], "이름이 앞서도 종류 순서가 먼저여야 한다")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_filter_keeps_only_that_category_in_order(self):
        cake, bread = self._two_categories()
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        self.assertEqual(names(self.rows("/products/?category=cake")), ["녹차 롤", "호두 롤"])
        self.assertEqual(names(self.rows("/products/?category=bread")), ["우유 식빵"])

    # ---- R3 ----

    def _ingredients_of(self, ingredients):
        cake = make_category("케이크", "cake", 1)
        make_product("시험 롤", cake, ingredients=ingredients)
        return self.cell("시험 롤", "ingredients")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_shown_without_extra(self):
        self.assertEqual(self._ingredients_of(["버터", "밀가루", "달걀"]), "달걀, 밀가루, 버터")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients_add_one_more(self):
        self.assertEqual(self._ingredients_of(["달걀", "밀가루", "버터", "설탕"]), "달걀, 밀가루, 버터 외 1개")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_five_ingredients_sorted_and_two_more(self):
        self.assertEqual(self._ingredients_of(["호두", "버터", "밀가루", "설탕", "달걀"]), "달걀, 밀가루, 버터 외 2개")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_no_ingredients_blank(self):
        self.assertEqual(self._ingredients_of([]), "")

    # ---- R4 ----

    def _stock_of(self, stocks, reviews=()):
        cake = make_category("케이크", "cake", 1)
        make_product("시험 롤", cake, stocks=stocks, reviews=reviews)
        return self.cell("시험 롤", "stock")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_only_open_stores_summed(self):
        main, gangnam, suwon = make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)
        # 리뷰가 여럿인 상품으로 확인한다: 재고와 리뷰를 함께 묶어 세면 합계가 리뷰 수만큼 부풀기 때문
        stock = self._stock_of([(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 5, (1, True)])
        self.assertEqual(stock, "7개", "본점 3 + 강남점 4 + 수원점(휴업) 10 → 7개여야 한다")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_single_open_unit_shows_count(self):
        self.assertEqual(self._stock_of([(make_store(), 1)]), "1개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_only_closed_store_stock_is_soldout(self):
        self.assertEqual(self._stock_of([(make_store(), 0), (make_store(is_open=False), 5)]), "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_no_stock_rows_is_soldout(self):
        self.assertEqual(self._stock_of([]), "품절")

    # ---- R5 ----

    def _rating_of(self, reviews):
        cake = make_category("케이크", "cake", 1)
        make_product("시험 롤", cake, reviews=reviews)
        return self.cell("시험 롤", "rating")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_hidden_excluded_and_half_rounds_up(self):
        self.assertEqual(self._rating_of([4, 4, 5, 4, (1, True)]), "4.3 (4)", "평균 4.25는 4.3(Python round는 4.2)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_average_just_below_half_rounds_down(self):
        self.assertEqual(self._rating_of([4, 4, 4, 4, 5]), "4.2 (5)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_visible_review_with_hidden(self):
        self.assertEqual(self._rating_of([5, (1, True)]), "5.0 (1)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_only_hidden_reviews_is_none(self):
        self.assertEqual(self._rating_of([(1, True)]), "리뷰 없음")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_reviews_is_none(self):
        self.assertEqual(self._rating_of([]), "리뷰 없음")

    # ---- R6 ----

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail_page(self):
        cake = make_category("케이크", "cake", 1)
        make_product("호두 롤", cake, slug="cake-001")
        row = by_name(self.rows())["호두 롤"]
        self.assertEqual(row["href"], "/products/cake-001/")
        response = self.client.get(row["href"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PRODUCT_NAME.search(response.content.decode("utf-8")).group(1).strip(), "호두 롤")

    # ---- R7 ----

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_visible_on_next_request(self):
        main, gangnam = make_store("본점"), make_store("강남점")
        cake = make_category("케이크", "cake", 1)
        product = make_product("시험 롤", cake, stocks=[(main, 3), (gangnam, 4)])
        self.assertEqual(self.cell("시험 롤", "stock"), "7개")
        Stock.objects.filter(store=main, product=product).update(quantity=8)
        self.assertEqual(self.cell("시험 롤", "stock"), "12개", "본점 재고 3 → 8로 바꾼 뒤 다시 열면 12개(8 + 4)여야 한다")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_visible_on_next_request(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("시험 롤", cake, reviews=[4])
        self.assertEqual(self.cell("시험 롤", "rating"), "4.0 (1)")
        added = Review.objects.create(product=product, rating=2)
        self.assertEqual(self.cell("시험 롤", "rating"), "3.0 (2)", "별점 2 리뷰를 더한 뒤 다시 열면 3.0 (2)여야 한다")
        Review.objects.filter(pk=added.pk).update(is_hidden=True)
        self.assertEqual(self.cell("시험 롤", "rating"), "4.0 (1)", "그 리뷰를 숨기면 다시 4.0 (1)이어야 한다")

    # ---- D1 ----

    # 상품 상세에서 리뷰 머리에 평균 별점을 보여 준다
    def test_d1_detail_rating_matches_list_rating(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("시험 롤", cake, reviews=[4, 4, 5, 4, (1, True)])
        self.assertEqual(self.detail_rating(product.slug), "4.3 (4)")
        self.assertEqual(self.cell("시험 롤", "rating"), "4.3 (4)", "같은 상품의 목록 별점과 같아야 한다")

    # 상품 상세에서 리뷰 머리에 평균 별점을 보여 준다
    def test_d1_detail_rating_without_reviews(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("시험 롤", cake)
        self.assertEqual(self.detail_rating(product.slug), "리뷰 없음")
