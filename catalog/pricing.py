"""회원가 계산 한 곳(업무 규칙 P1~P4). 상세, 장바구니, 주문, 목록의 회원가 칸이 모두 여기를 부른다."""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%). 운영 설정 한 곳에서만 읽는다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def member_price(price, tier):
    """정가와 회원 등급으로 화면에 보일 단가(원)를 계산한다.

    할인이 없는 등급은 정가(P1), 있으면 정가 x (100 - 할인율) / 100에서 10원 미만을 버린다(P2).
    """
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10
