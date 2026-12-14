# 기능 매핑 - 기능, 코드, 테스트를 잇는다

고친 파일에서 다시 돌릴 테스트를 바로 찾는 표다. 선별 규칙은 CLAUDE.md 「공통 규칙」, ID 규칙은 「이름 규칙」을 따른다.

- 한 행 = 기능 하나. 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID -> 이름) | 검증 기준 번호.
- 코드 칸: 그 기능을 계산하거나 보여 주는 코드. 모든 화면이 실행하는 코드는 「공용」을 붙인다. 칸 안의 항목은 `<br>`로 나눈다.
- 테스트 칸: `T-ID -> 테스트 함수 이름`을 `<br>`로 나눠 적는다. 테스트 전 기능은 비워 둔다(ID 검사가 건너뛴다).
- 문제 1 테스트는 베이스라인(`baseline-1`) 뒤 고치지 않는 파일이라 주석 끝에 ID가 없다. ID 검사는 주석에 ID가 없는 테스트를 건너뛴다.
- 테스트 하나만 돌릴 때: `.\.venv\Scripts\python.exe manage.py test catalog.tests.test_1_features -k test_r4` (`-k`는 테스트 이름에 들어 있는 글자).
- 메인 대화가 두 담당의 보고를 받아 한 번에 고쳐 적는다.

## 문제 1 상품 목록

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID -> 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list | T-CATALOG-001-FUNC-001 -> test_r1_only_active_products_listed<br>T-CATALOG-001-FUNC-002 -> test_r1_no_active_products_shows_empty_message | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list | T-CATALOG-002-FUNC-001 -> test_r2_category_order_then_name_order<br>T-CATALOG-002-FUNC-002 -> test_r2_category_order_beats_name_order<br>T-CATALOG-002-FUNC-003 -> test_r2_category_filter_keeps_only_that_category_in_order | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names<br>templates/catalog/product_list.html | T-CATALOG-003-FUNC-001 -> test_r3_three_ingredients_shown_without_extra<br>T-CATALOG-003-FUNC-002 -> test_r3_four_ingredients_add_one_more<br>T-CATALOG-003-FUNC-003 -> test_r3_five_ingredients_sorted_and_two_more<br>T-CATALOG-003-FUNC-004 -> test_r3_no_ingredients_blank | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total<br>templates/catalog/product_list.html | T-CATALOG-004-FUNC-001 -> test_r4_only_open_stores_summed<br>T-CATALOG-004-FUNC-002 -> test_r4_single_open_unit_shows_count<br>T-CATALOG-004-FUNC-003 -> test_r4_only_closed_store_stock_is_soldout<br>T-CATALOG-004-FUNC-004 -> test_r4_no_stock_rows_is_soldout | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | catalog/models.py:Product.rating_summary<br>templates/catalog/product_list.html | T-CATALOG-005-FUNC-001 -> test_r5_hidden_excluded_and_half_rounds_up<br>T-CATALOG-005-FUNC-002 -> test_r5_average_just_below_half_rounds_down<br>T-CATALOG-005-FUNC-003 -> test_r5_single_visible_review_with_hidden<br>T-CATALOG-005-FUNC-004 -> test_r5_only_hidden_reviews_is_none<br>T-CATALOG-005-FUNC-005 -> test_r5_no_reviews_is_none | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html<br>catalog/shop_views.py:product_detail | T-CATALOG-006-FUNC-001 -> test_r6_name_links_to_detail_page | R6 |
| F-CATALOG-007 | 재고, 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list<br>catalog/models.py:Product.stock_total<br>catalog/models.py:Product.rating_summary | T-CATALOG-007-FUNC-001 -> test_r7_stock_change_visible_on_next_request<br>T-CATALOG-007-FUNC-002 -> test_r7_review_change_visible_on_next_request | R7 |
| F-CATALOG-008 | 상품 상세에서 리뷰 머리에 평균 별점을 보여 준다 | catalog/models.py:Product.rating_summary<br>templates/catalog/product_detail.html | T-CATALOG-008-FUNC-001 -> test_d1_detail_rating_matches_list_rating<br>T-CATALOG-008-FUNC-002 -> test_d1_detail_rating_without_reviews | D1 |
| F-CATALOG-009 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list<br>catalog/models.py:Product.ingredient_names<br>catalog/models.py:Product.stock_total<br>catalog/models.py:Product.rating_summary | T-CATALOG-009-PERF-001 -> test_g1_query_count_independent_of_product_count | G1 |

## 문제 2 회원가 (테스트 칸은 3단계에 채운다)

`catalog/pricing.py`는 이번 수정에서 만든 파일이다(회원가 계산과 할인율 읽기 한 벌). 「공용」은 모든 화면이 실행하는 코드다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID -> 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/shop_views.py:product_detail<br>catalog/shop_views.py:cart_view<br>catalog/shop_views.py:order_create<br>catalog/templatetags/member.py:member_price<br>catalog/pricing.py:member_price, discount_rate | T-PRICING-001-FUNC-001 -> test_p1_basic_tier_sees_list_price_everywhere | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/shop_views.py:product_detail<br>catalog/shop_views.py:cart_view<br>catalog/shop_views.py:order_create<br>catalog/templatetags/member.py:member_price<br>catalog/pricing.py:member_price, discount_rate | T-PRICING-002-FUNC-001 -> test_p2_gold_price_drops_under_ten_won | P2 |
| F-PRICING-003 | 줄 금액은 단가 x 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/shop_views.py:cart_view<br>catalog/shop_views.py:order_create | T-PRICING-003-FUNC-001 -> test_p3_line_is_unit_times_quantity_and_total_is_sum | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | catalog/context_processors.py:member(공용)<br>templates/partials/header_extra.html(공용)<br>catalog/pricing.py:member_price, discount_rate | T-PRICING-004-FUNC-001 -> test_p4_banner_rate_matches_applied_rate | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/shop_views.py:product_detail<br>catalog/shop_views.py:cart_view<br>catalog/shop_views.py:order_create<br>catalog/pricing.py:member_price, discount_rate | T-PRICING-005-REG-001 -> test_c1_cart_unit_matches_detail_price | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | catalog/shop_views.py:product_detail<br>catalog/shop_views.py:cart_view<br>catalog/shop_views.py:order_create<br>catalog/templatetags/member.py:member_price<br>catalog/context_processors.py:member(공용)<br>templates/partials/header_extra.html(공용)<br>catalog/pricing.py:member_price, discount_rate | T-PRICING-006-REG-001 -> test_g1_setting_change_reaches_all_five_screens | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | catalog/shop_views.py<br>catalog/templatetags/member.py<br>catalog/context_processors.py(공용)<br>templates/partials/header_extra.html(공용)<br>catalog/pricing.py:member_price, discount_rate | T-PRICING-007-REG-001 -> test_g2_rate_read_from_setting_once_and_no_literals | G2 |
| F-COMMON-001 | 머리글에서 회원 등급을 고르면 이후 모든 화면에 그 등급이 적용된다(새 기능 후보) | catalog/shop_views.py:set_tier<br>catalog/context_processors.py:member(공용)<br>templates/partials/header_extra.html(공용) | | |
| F-COMMON-002 | 머리글 메뉴에 담은 장바구니 개수가 보인다(새 기능 후보) | catalog/context_processors.py:member(공용) | | |

## 문제 3 픽업 예약 (테스트 칸은 3단계에 채운다)

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID -> 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new | T-PICKUP-001-FUNC-001 -> test_ok_valid_reservation_saved_with_one_notification | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new | T-PICKUP-002-FUNC-001 -> test_rp2_pickup_time_within_hours_until_30_min_before_close | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new | T-PICKUP-003-FUNC-001 -> test_rp3_pickup_from_two_hours_after_now | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new | T-PICKUP-004-FUNC-001 -> test_rp4_pickup_date_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new | T-PICKUP-005-FUNC-001 -> test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new | T-PICKUP-006-FUNC-001 -> test_rp6_same_time_over_daily_limit_shows_remaining | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new | T-PICKUP-007-FUNC-001 -> test_prio_first_violated_rule_message_only | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new<br>reservations/models.py:PickupSetting.closed_weekday | T-PICKUP-008-REG-001 -> test_c1_closed_weekday_rejected_and_other_weekday_accepted | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new<br>reservations/models.py:DailyCapacity | T-PICKUP-009-REG-001 -> test_c2_daily_limit_counts_all_times_of_the_day | C2 |
