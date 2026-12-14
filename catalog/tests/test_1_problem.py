"""문제 1 상품 목록: 문제를 재현하는 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤에 통과해야 한다."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_products

MAX_QUERIES = 8


class ProblemTests(TestCase):
    def count_queries(self):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get("/products/")
        self.assertEqual(response.status_code, 200)
        return len(captured.captured_queries)

    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_independent_of_product_count(self):
        make_products(5)
        few = self.count_queries()
        make_products(20)
        many = self.count_queries()
        self.assertEqual(
            many,
            few,
            f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가). 증가가 0이어야 한다",
        )
        self.assertLessEqual(many, MAX_QUERIES, f"상품 25개 → 쿼리 {many}개. {MAX_QUERIES}개 이하여야 한다")
