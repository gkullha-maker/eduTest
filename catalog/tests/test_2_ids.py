"""문제 2 쪽 ID 검사: catalog 앱의 DOMAIN(CATALOG, PRICING, COMMON)을 본다. 로직은 catalog/tests/ids.py."""

from django.test import SimpleTestCase

from catalog.tests.ids import IdCheckMixin


class IdTests(IdCheckMixin, SimpleTestCase):
    DOMAINS = ("CATALOG", "PRICING", "COMMON")
