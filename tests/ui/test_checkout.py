"""Checkout page: data-driven form cases, terms, new browser tab, double click, stock race."""
import pytest
from selenium.webdriver.common.action_chains import ActionChains

from framework.api_client import ApiClient
from framework.assertions import assert_status
from framework.builders import VALID_PASSWORD, unique_username
from framework.data_loader import cases, load_csv, resolve

pytestmark = pytest.mark.ui


@pytest.fixture
def product(make_product):
    return make_product(price_cents=25_000, stock=100)


@pytest.fixture
def ready(ui, shop_user, product):
    """Signed in, with 2 of the product in the cart."""
    shop_user.api.add_to_cart(product["id"], 2)
    ui.sign_in(shop_user)
    return ui


def orders_of(db, user_id):
    return db.scalar("SELECT COUNT(*) FROM orders WHERE user_id = ?", (user_id,))


@pytest.mark.data_driven
@pytest.mark.parametrize("case", cases(load_csv("checkout_cases.csv")))
def test_checkout_cases(ready, db, user_id, product, case):
    checkout = ready.checkout.load()
    checkout.pay(resolve(case["full_name"]), resolve(case["address"]), resolve(case["postcode"]),
                 resolve(case["card"]))
    if case["expect"] == "success":
        checkout.wait_for_path("/confirmation")
        ready.confirmation.wait_until_shown()
        assert orders_of(db, user_id) == 1
    else:
        assert checkout.message() == case["message"]
        assert checkout.current_path == "/checkout"
        assert orders_of(db, user_id) == 0
        assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 100
        assert db.scalar("SELECT quantity FROM cart_items WHERE user_id = ?", (user_id,)) == 2


@pytest.mark.smoke
def test_placing_an_order_shows_the_confirmation_and_empties_the_cart(ready, shop_user, product, db, user_id):
    ready.checkout.load().pay("Asha Rao", "12 Marine Drive, Mumbai", "400020", "4111 1111 1111 1111")
    ready.confirmation.wait_until_shown()
    confirmation = ready.confirmation
    assert confirmation.items() == [(product["name"], 2, 25_000)]
    assert confirmation.ship_to() == "Asha Rao, 12 Marine Drive, Mumbai, 400020"
    assert confirmation.totals() == (50_000, 0, 4_900, 54_900)
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 98
    assert db.scalar("SELECT COUNT(*) FROM cart_items WHERE user_id = ?", (user_id,)) == 0
    assert confirmation.cart_count() == 0


@pytest.mark.negative
def test_terms_must_be_accepted(ready, db, user_id):
    checkout = ready.checkout.load()
    checkout.pay("Asha Rao", "12 Marine Drive, Mumbai", "400020", "4111 1111 1111 1111", accept_terms=False)
    assert checkout.message() == "Please accept the terms and conditions"
    assert orders_of(db, user_id) == 0


def test_terms_link_opens_a_second_tab_and_leaves_the_form_alone(ready):
    checkout = ready.checkout.load()
    checkout.fill("Asha Rao", "12 Marine Drive, Mumbai", "400020", "4111 1111 1111 1111")
    first_tab = checkout.open_terms_in_new_tab()
    assert checkout.tab_count() == 2
    assert ready.terms.heading() == "Terms and conditions"
    checkout.driver.close()                       # close the new tab
    checkout.driver.switch_to.window(first_tab)   # and go back to the first one
    assert checkout.current_path == "/checkout"
    assert checkout.visible(checkout.FULL_NAME).get_attribute("value") == "Asha Rao"


def test_checkout_with_an_empty_cart(ui, shop_user):
    ui.sign_in(shop_user)
    checkout = ui.checkout.load()
    assert checkout.is_empty()
    assert not checkout.is_visible(checkout.PLACE_ORDER)


@pytest.mark.regression
def test_double_click_on_place_order_creates_one_order(ready, db, user_id, product):
    checkout = ready.checkout.load()
    checkout.fill("Asha Rao", "12 Marine Drive, Mumbai", "400020", "4111 1111 1111 1111")
    checkout.accept_terms()
    button = checkout.visible(checkout.PLACE_ORDER)
    ActionChains(checkout.driver).double_click(button).perform()
    checkout.wait_for_path("/confirmation")
    ready.confirmation.wait_until_shown()
    assert orders_of(db, user_id) == 1
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 98


@pytest.mark.negative
def test_someone_else_buys_the_last_items_first(ui, server, shop_user, make_product, db, user_id):
    scarce = make_product(stock=2)
    shop_user.api.add_to_cart(scarce["id"], 2)
    ui.sign_in(shop_user)
    checkout = ui.checkout.load()                      # the page loads while the stock is still there

    rival = ApiClient(server.base_url)
    assert_status(rival.register(unique_username(), VALID_PASSWORD), 201)
    assert_status(rival.add_to_cart(scarce["id"], 1), 200)
    assert_status(rival.checkout({"full_name": "Rival", "address": "1 Rival Road", "postcode": "400001",
                                  "card_number": "4111111111111111"}), 201)
    rival.close()

    checkout.pay("Asha Rao", "12 Marine Drive, Mumbai", "400020", "4111 1111 1111 1111")
    assert checkout.message() == f"Not enough stock for {scarce['name']}"
    assert orders_of(db, user_id) == 0
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (scarce["id"],)) == 1


def test_a_rejected_order_can_be_corrected_and_sent_again(ready, db, user_id):
    checkout = ready.checkout.load()
    checkout.pay("Asha Rao", "12 Marine Drive, Mumbai", "012345", "4111 1111 1111 1111")
    assert checkout.message() == "Postcode must be 6 digits and not start with 0"
    checkout.fill("Asha Rao", "12 Marine Drive, Mumbai", "400020", "4111 1111 1111 1111")
    checkout.place_order()
    checkout.wait_for_path("/confirmation")
    assert orders_of(db, user_id) == 1
