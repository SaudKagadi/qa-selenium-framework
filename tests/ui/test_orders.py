"""Order history and the order confirmation page."""
import pytest

from framework.api_client import ApiClient
from framework.assertions import assert_status
from framework.builders import VALID_PASSWORD, checkout_form, unique_username

pytestmark = pytest.mark.ui


def buy(api, product_id, quantity):
    assert_status(api.add_to_cart(product_id, quantity), 200)
    response = api.checkout(checkout_form())
    assert_status(response, 201)
    return response.json()["order_id"]


def test_no_orders_yet(ui, shop_user):
    ui.sign_in(shop_user)
    assert ui.orders.load().is_empty()


@pytest.mark.smoke
def test_orders_are_listed_newest_first_with_units_and_totals(ui, shop_user, make_product):
    item = make_product(price_cents=10_000, stock=50)
    first = buy(shop_user.api, item["id"], 1)       # 100.00 + 49.00 shipping
    second = buy(shop_user.api, item["id"], 11 - 1)  # 1000.00, shipping free
    ui.sign_in(shop_user)
    rows = ui.orders.load().rows()
    assert [(r.order_id, r.units, r.total_cents) for r in rows] == [(second, 10, 100_000), (first, 1, 14_900)]


def test_view_opens_the_order_details(ui, shop_user, make_product):
    item = make_product(price_cents=10_000)
    order_id = buy(shop_user.api, item["id"], 2)
    ui.sign_in(shop_user)
    ui.orders.load().view(order_id)
    ui.confirmation.wait_until_shown()
    assert ui.confirmation.order_id() == order_id
    assert ui.confirmation.items() == [(item["name"], 2, 10_000)]


@pytest.mark.security
def test_one_person_cannot_open_another_persons_order(ui, server, shop_user, make_product):
    owner = ApiClient(server.base_url)
    assert_status(owner.register(unique_username(), VALID_PASSWORD), 201)
    order_id = buy(owner, make_product()["id"], 1)
    owner.close()

    ui.sign_in(shop_user)
    ui.confirmation.load(order_id)
    assert ui.confirmation.error_message() == "Order not found"


@pytest.mark.negative
@pytest.mark.parametrize("value", ["abc", "-1", "0", "999999999"])
def test_confirmation_page_with_a_bad_order_number(ui, shop_user, value):
    ui.sign_in(shop_user)
    ui.confirmation.load(value)
    assert ui.confirmation.error_message() == "Order not found"
