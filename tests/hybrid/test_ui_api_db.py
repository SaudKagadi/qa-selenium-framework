"""One scenario, three layers: what a person does in the browser must match what
the API returns and what is stored in the database."""
import pytest

from framework.api_client import ApiClient
from framework.assertions import assert_status
from framework.builders import VALID_PASSWORD, checkout_form, rupees, unique_username
from tests.helpers import put_in_cart

pytestmark = [pytest.mark.hybrid, pytest.mark.ui]


def test_adding_to_the_cart_in_the_browser_is_stored_in_the_database(ui, shop_user, make_product, db, user_id):
    item = make_product(price_cents=15_000, stock=20)
    ui.sign_in(shop_user)
    ui.shop.load()
    ui.shop.add_to_cart(item["name"])
    ui.shop.wait_for_cart_count(1)
    ui.shop.add_to_cart(item["name"])
    ui.shop.wait_for_cart_count(2)
    assert db.all("SELECT product_id, quantity FROM cart_items WHERE user_id = ?", (user_id,)) == [
        {"product_id": item["id"], "quantity": 2}]
    assert shop_user.api.cart().json()["item_count"] == 2


@pytest.mark.smoke
def test_cart_totals_agree_in_browser_api_and_sql(ui, shop_user, db, user_id):
    put_in_cart(shop_user.api, [("Spiral Notebook", 3), ("Gel Pen Pack", 2)])   # 297 + 240
    ui.sign_in(shop_user)
    shown = ui.cart.load().summary()
    api_cart = shop_user.api.cart().json()
    sql_subtotal = db.scalar(
        "SELECT SUM(p.price_cents * c.quantity) FROM cart_items c JOIN products p ON p.id = c.product_id "
        "WHERE c.user_id = ?", (user_id,))
    assert shown.subtotal == api_cart["subtotal_cents"] == sql_subtotal == 53_700
    assert shown.total == api_cart["total_cents"] == 58_600          # + Rs. 49 shipping


@pytest.mark.smoke
def test_an_order_placed_in_the_browser_is_stored_correctly(ui, shop_user, make_product, db, user_id):
    item = make_product(price_cents=25_000, stock=10)
    shop_user.api.add_to_cart(item["id"], 3)                       # 750.00
    shop_user.api.apply_code("SAVE10")                             # - 75.00 -> 675.00 + 49.00 shipping
    ui.sign_in(shop_user)
    ui.checkout.load().pay("Asha Rao", "12 Marine Drive, Mumbai", "400020", "4111 1111 1111 1111")
    ui.confirmation.wait_until_shown()
    order_id = ui.confirmation.order_id()
    assert ui.confirmation.total_text() == rupees(72_400) == "Rs. 724.00"

    order = db.one("SELECT * FROM orders WHERE id = ?", (order_id,))
    assert (order["user_id"], order["status"], order["subtotal_cents"], order["discount_cents"],
            order["shipping_cents"], order["total_cents"], order["code"]) == (
        user_id, "PLACED", 75_000, 7_500, 4_900, 72_400, "SAVE10")
    assert (order["full_name"], order["address"], order["postcode"]) == (
        "Asha Rao", "12 Marine Drive, Mumbai", "400020")
    assert db.all("SELECT product_id, quantity, unit_price_cents FROM order_items WHERE order_id = ?",
                  (order_id,)) == [{"product_id": item["id"], "quantity": 3, "unit_price_cents": 25_000}]
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (item["id"],)) == 7
    assert db.scalar("SELECT COUNT(*) FROM cart_items WHERE user_id = ?", (user_id,)) == 0
    assert db.scalar("SELECT code FROM carts WHERE user_id = ?", (user_id,)) is None
    assert shop_user.api.order(order_id).json()["total_cents"] == 72_400


def test_every_stored_order_adds_up(ui, shop_user, make_product, db):
    """A data-integrity check in SQL: totals and line items must agree for every order."""
    buy = make_product(price_cents=33_300, stock=20)
    shop_user.api.add_to_cart(buy["id"], 4)
    assert_status(shop_user.api.checkout(checkout_form()), 201)
    wrong_total = db.all("SELECT id FROM orders WHERE total_cents != subtotal_cents - discount_cents + shipping_cents")
    wrong_subtotal = db.all(
        "SELECT o.id FROM orders o WHERE o.subtotal_cents != "
        "(SELECT SUM(quantity * unit_price_cents) FROM order_items WHERE order_id = o.id)")
    assert wrong_total == [] and wrong_subtotal == []


def test_each_person_has_their_own_cart(ui, server, shop_user, make_product, new_driver, settings):
    from tests.conftest import Pages
    item = make_product()
    ui.sign_in(shop_user)
    ui.shop.load()
    ui.shop.add_to_cart(item["name"])
    ui.shop.wait_for_cart_count(1)

    other_api = ApiClient(server.base_url)
    assert_status(other_api.register(unique_username(), VALID_PASSWORD), 201)
    class Holder:   # a tiny stand-in with the attributes sign_in needs
        api = other_api
    second = Pages(new_driver(), server.base_url, settings)
    second.sign_in(Holder)
    second.shop.load()
    assert second.shop.cart_count() == 0
    other_api.close()


@pytest.mark.boundary
@pytest.mark.parametrize("price_cents, shown", [(1, "Rs. 0.01"), (10_000_000, "Rs. 100000.00"), (99_999, "Rs. 999.99")])
def test_extreme_prices_are_formatted_correctly(ui, shop_user, make_product, price_cents, shown):
    item = make_product(price_cents=price_cents)
    ui.sign_in(shop_user)
    ui.shop.load()
    assert ui.shop.card(item["name"]).price_text == shown


def test_an_account_created_in_the_browser_can_log_in_through_the_api(ui, api, db):
    username = unique_username("web")
    ui.register.load()
    ui.register.register(username, VALID_PASSWORD)
    ui.register.wait_for_path("/shop")
    assert_status(api.login(username, VALID_PASSWORD), 200)
    assert db.scalar("SELECT role FROM users WHERE username = ?", (username,)) == "customer"
