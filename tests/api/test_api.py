"""API tests without a browser: fast checks of the rules the pages rely on."""
import pytest

from framework.assertions import assert_detail, assert_status
from framework.builders import VALID_PASSWORD, checkout_form, product_payload, unique_username

pytestmark = pytest.mark.api


@pytest.mark.smoke
def test_health(api):
    assert_status(api.health(), 200)


@pytest.mark.smoke
def test_register_logs_the_new_user_in(api):
    name = unique_username()
    assert_status(api.register(name, VALID_PASSWORD), 201)
    assert api.me().json() == {"username": name, "role": "customer"}


@pytest.mark.negative
def test_duplicate_username_is_409_in_any_letter_case(api, shop_user):
    assert_detail(api.register(shop_user.username.upper(), VALID_PASSWORD), 409, "Username is already taken")


@pytest.mark.negative
def test_unknown_user_and_wrong_password_look_the_same(api, shop_user):
    unknown = api.login("nobody_" + unique_username(), VALID_PASSWORD)
    wrong = api.login(shop_user.username, "WrongPass1!")
    assert (unknown.status_code, unknown.json()) == (wrong.status_code, wrong.json())
    assert unknown.status_code == 401


@pytest.mark.negative
def test_account_locks_after_three_failures_and_stays_locked(api, shop_user):
    for _ in range(2):
        assert_status(api.login(shop_user.username, "WrongPass1!"), 401)
    assert_status(api.login(shop_user.username, "WrongPass1!"), 423)
    assert_status(api.login(shop_user.username, shop_user.password), 423)


@pytest.mark.negative
@pytest.mark.parametrize("method, path", [
    ("GET", "/api/me"), ("GET", "/api/cart"), ("POST", "/api/cart/items"), ("POST", "/api/checkout"),
    ("GET", "/api/orders"), ("GET", "/api/orders/1"), ("POST", "/api/admin/products"),
])
def test_protected_endpoints_need_a_login(api, method, path):
    assert_status(api.request(method, path, json={}), 401)


def test_customers_cannot_create_products_but_admins_can(api, shop_user, admin_api):
    assert_status(shop_user.api.create_product(product_payload()), 403)
    assert_status(admin_api.create_product(product_payload()), 201)


@pytest.mark.negative
@pytest.mark.boundary
@pytest.mark.parametrize("payload, message", [
    ({"name": "", "price_cents": 100, "stock": 1}, "Name must be 1-100 characters"),
    ({"name": "x" * 101, "price_cents": 100, "stock": 1}, "Name must be 1-100 characters"),
    ({"name": "ok", "price_cents": 0, "stock": 1}, "Price must be between 1 and 10000000 cents"),
    ({"name": "ok", "price_cents": 10_000_001, "stock": 1}, "Price must be between 1 and 10000000 cents"),
    ({"name": "ok", "price_cents": 100, "stock": -1}, "Stock must be between 0 and 100000"),
    ({"name": "ok", "price_cents": "100", "stock": 1}, "Price must be a whole number"),
    ({"name": "ok", "price_cents": True, "stock": 1}, "Price must be a whole number"),
])
def test_product_validation(admin_api, payload, message):
    assert_detail(admin_api.create_product(payload), 422, message)


def test_products_are_sorted_as_asked(api):
    prices = [p["price_cents"] for p in api.products(sort="price_asc").json()["items"]]
    assert prices == sorted(prices)
    assert_detail(api.products(sort="size"), 422, "sort must be name, price_asc or price_desc")
    assert_detail(api.products(q="x" * 51), 422, "Search text must be at most 50 characters")


@pytest.mark.negative
@pytest.mark.boundary
@pytest.mark.parametrize("quantity, status", [(0, 422), (1, 200), (10, 200), (11, 422), (True, 422), ("2", 422)])
def test_cart_quantity_limits(shop_user, make_product, quantity, status):
    item = make_product(stock=50)
    assert_status(shop_user.api.add_to_cart(item["id"], quantity), status)


@pytest.mark.negative
def test_cart_refuses_out_of_stock_and_missing_products(shop_user, make_product):
    assert_detail(shop_user.api.add_to_cart(make_product(stock=0)["id"]), 409, "Out of stock")
    assert_detail(shop_user.api.add_to_cart(999_999_999), 404, "Product not found")


def test_adding_the_same_product_twice_merges_the_lines(shop_user, make_product):
    item = make_product(stock=50)
    shop_user.api.add_to_cart(item["id"], 4)
    cart = shop_user.api.add_to_cart(item["id"], 3).json()
    assert [(i["product_id"], i["quantity"]) for i in cart["items"]] == [(item["id"], 7)]
    assert_detail(shop_user.api.add_to_cart(item["id"], 4), 409, "You can buy at most 10 of one item")


@pytest.mark.negative
def test_cart_changes_to_items_that_are_not_in_the_cart(shop_user, make_product):
    item = make_product()
    assert_detail(shop_user.api.set_quantity(item["id"], 2), 404, "Item is not in the cart")
    assert_detail(shop_user.api.remove_item(item["id"]), 404, "Item is not in the cart")


@pytest.mark.negative
def test_codes_need_a_cart_and_a_valid_name(shop_user):
    assert_detail(shop_user.api.apply_code("SAVE10"), 409, "Cart is empty")


@pytest.mark.negative
def test_checkout_with_an_empty_cart_is_refused(shop_user):
    assert_detail(shop_user.api.checkout(checkout_form()), 409, "Cart is empty")


@pytest.mark.negative
def test_declined_card_changes_nothing(shop_user, make_product, db, user_id):
    item = make_product(stock=10)
    shop_user.api.add_to_cart(item["id"], 2)
    assert_detail(shop_user.api.checkout(checkout_form(card_number="4111111111110000")), 402, "Payment declined")
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (item["id"],)) == 10
    assert db.scalar("SELECT COUNT(*) FROM orders WHERE user_id = ?", (user_id,)) == 0
    assert shop_user.api.cart().json()["item_count"] == 2


@pytest.mark.security
def test_orders_belong_to_their_owner(api, shop_user, make_product, server):
    item = make_product()
    shop_user.api.add_to_cart(item["id"])
    order_id = shop_user.api.checkout(checkout_form()).json()["order_id"]
    assert_status(shop_user.api.order(order_id), 200)
    from framework.api_client import ApiClient
    stranger = ApiClient(server.base_url)
    assert_status(stranger.register(unique_username(), VALID_PASSWORD), 201)
    assert_detail(stranger.order(order_id), 404, "Order not found")
    stranger.close()


@pytest.mark.boundary
def test_save10_rounds_the_discount_down_to_a_whole_paisa(shop_user, make_product):
    item = make_product(price_cents=999, stock=10)        # 10% of 999 is 99.9
    shop_user.api.add_to_cart(item["id"])
    cart = shop_user.api.apply_code("SAVE10").json()
    assert (cart["discount_cents"], cart["total_cents"]) == (99, 999 - 99 + 4_900)


@pytest.mark.boundary
@pytest.mark.parametrize("price_cents, shipping", [(100_000, 0), (99_999, 4_900)])
def test_free_shipping_starts_at_exactly_rs_1000(shop_user, make_product, price_cents, shipping):
    item = make_product(price_cents=price_cents, stock=10)
    shop_user.api.add_to_cart(item["id"])
    assert shop_user.api.cart().json()["shipping_cents"] == shipping


@pytest.mark.negative
@pytest.mark.parametrize("code, message", [
    ("EXPIRED20", "Code has expired"), ("NOPE", "Invalid code"), ("  ", "Enter a discount code"),
    ("FLAT500", "Code FLAT500 needs a subtotal of at least Rs. 2000.00"),
])
def test_codes_that_are_refused_with_something_in_the_cart(shop_user, make_product, code, message):
    shop_user.api.add_to_cart(make_product(price_cents=10_000)["id"])
    assert_detail(shop_user.api.apply_code(code), 422, message)


@pytest.mark.negative
def test_unicode_digits_do_not_count_as_digits(api):
    assert_status(api.register(unique_username(), "Password\u0663"), 422)
    assert_status(api.register(unique_username(), "Password1"), 201)
