"""문제 3 쪽 ID 검사: reservations 앱의 DOMAIN(PICKUP)을 본다. 로직은 catalog/tests/ids.py."""

from django.test import SimpleTestCase

from catalog.tests.ids import IdCheckMixin


class IdTests(IdCheckMixin, SimpleTestCase):
    DOMAINS = ("PICKUP",)
