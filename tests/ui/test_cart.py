"""Cart page: lines, quantity changes, removal (browser confirm box), totals from an Excel file, discount codes."""
import pytest

from framework.data_loader import cases, load_xlsx
from tests.helpers import cents, parse_items, put_in_cart

pytestmark = pytest.mark.ui


@pytest.fixture
def signed_in(ui, shop_user):
    ui.sign_in(shop_user)
    return ui


def test_empty_cart_shows_a_message_and_no_checkout_button(signed_in):
    cart = signed_in.cart.load()
    assert cart.is_empty()
    assert not cart.is_visible(cart.CHECKOUT)


@pytest.mark.smoke
def test_cart_lists_what_was_added_with_line_totals(signed_in, shop_user, make_product):
    pen = make_product(price_cents=12_000, stock=20)
    lamp = make_product(price_cents=129_900, stock=20)
    shop_user.api.add_to_cart(pen["id"], 3)
    shop_user.api.add_to_cart(lamp["id"], 1)
    lines = signed_in.cart.load().lines()
    assert [(l.name, l.unit_price_cents, l.quantity, l.line_total_cents) for l in lines] == [
        (pen["name"], 12_000, 3, 36_000),
        (lamp["name"], 129_900, 1, 129_900),
    ]
    assert signed_in.cart.cart_count() == 4


def test_changing_the_quantity_updates_line_total_summary_and_badge(signed_in, shop_user, make_product):
    item = make_product(price_cents=10_000, stock=100)
    shop_user.api.add_to_cart(item["id"], 1)
    cart = signed_in.cart.load()
    before = cart.renders()
    cart.set_quantity(item["name"], 3)
    cart.wait_for_render(before)
    assert cart.lines()[0].line_total_cents == 30_000
    assert cart.summary().subtotal == 30_000
    cart.wait_for_cart_count(3)


def test_setting_the_quantity_to_zero_removes_the_line(signed_in, shop_user, make_product):
    item = make_product()
    shop_user.api.add_to_cart(item["id"], 2)
    cart = signed_in.cart.load()
    cart.set_quantity(item["name"], 0)
    assert cart.is_empty()
    cart.wait_for_cart_count(0)


@pytest.mark.negative
@pytest.mark.parametrize("typed, message", [
    ("2.5", "Quantity must be a whole number"),
    ("", "Quantity must be a whole number"),
    ("-1", "Quantity must be between 0 and 10"),
    ("11", "Quantity must be between 0 and 10"),
])
def test_invalid_quantities_are_refused_and_nothing_changes(signed_in, shop_user, make_product, typed, message):
    item = make_product(stock=100)
    shop_user.api.add_to_cart(item["id"], 2)
    cart = signed_in.cart.load()
    cart.set_quantity(item["name"], typed)
    assert cart.message() == message
    assert cart.lines()[0].quantity == 2


@pytest.mark.negative
def test_quantity_above_stock_is_refused(signed_in, shop_user, make_product):
    item = make_product(stock=4)
    shop_user.api.add_to_cart(item["id"], 1)
    cart = signed_in.cart.load()
    cart.set_quantity(item["name"], 5)
    assert cart.message() == "Only 4 in stock"
    assert cart.lines()[0].quantity == 1


def test_remove_asks_for_confirmation_and_removes_after_yes(signed_in, shop_user, make_product, db, user_id):
    keep, drop = make_product(), make_product()
    shop_user.api.add_to_cart(keep["id"])
    shop_user.api.add_to_cart(drop["id"])
    cart = signed_in.cart.load()
    assert cart.remove(drop["name"], confirm=True) == f"Remove {drop['name']} from your cart?"
    assert cart.message() == f"Removed {drop['name']}"
    assert [l.name for l in cart.lines()] == [keep["name"]]
    assert db.scalar("SELECT COUNT(*) FROM cart_items WHERE user_id = ?", (user_id,)) == 1


def test_choosing_cancel_in_the_confirm_box_keeps_the_item(signed_in, shop_user, make_product, db, user_id):
    item = make_product()
    shop_user.api.add_to_cart(item["id"])
    cart = signed_in.cart.load()
    cart.remove(item["name"], confirm=False)
    assert [l.name for l in cart.lines()] == [item["name"]]
    assert db.scalar("SELECT COUNT(*) FROM cart_items WHERE user_id = ?", (user_id,)) == 1


# ------------------------------------------------------- totals from an Excel file

@pytest.mark.data_driven
@pytest.mark.parametrize("case", cases(load_xlsx("pricing_cases.xlsx", "pricing")))
def test_pricing_cases_from_excel(signed_in, shop_user, case):
    put_in_cart(shop_user.api, parse_items(case["items"]))
    cart = signed_in.cart.load()
    if case["code"]:
        assert cart.apply_code(case["code"]) == f"Code {case['code'].upper()} applied"
    summary = cart.summary()
    assert (summary.subtotal, summary.discount, summary.shipping, summary.total) == (
        cents(case["subtotal"]), cents(case["discount"]), cents(case["shipping"]), cents(case["total"]),
    ), case["note"]


# ------------------------------------------------------------------ discount codes

@pytest.fixture
def cart_with_a_mug(signed_in, shop_user):
    put_in_cart(shop_user.api, [("Coffee Mug", 1)])
    return signed_in.cart.load()


@pytest.mark.negative
@pytest.mark.parametrize("code, message", [
    ("BOGUS", "Invalid code"),
    ("EXPIRED20", "Code has expired"),
    ("", "Enter a discount code"),
    ("   ", "Enter a discount code"),
    ("FLAT500", "Code FLAT500 needs a subtotal of at least Rs. 2000.00"),
])
def test_codes_that_are_refused(cart_with_a_mug, code, message):
    assert cart_with_a_mug.apply_code(code) == message
    assert cart_with_a_mug.summary().discount == 0
    assert not cart_with_a_mug.remove_code_visible()


def test_a_code_can_be_removed_again(cart_with_a_mug):
    cart = cart_with_a_mug
    cart.apply_code("SAVE10")
    assert cart.summary().discount == 2_500
    cart.clear_code()
    assert cart.summary().discount == 0
    assert not cart.remove_code_visible()


def test_an_applied_code_is_remembered_after_reload(cart_with_a_mug):
    cart = cart_with_a_mug
    cart.apply_code("SAVE10")
    cart.load()
    cart.wait_for_exact_text(cart.CODE_MESSAGE, "Code SAVE10 applied")
    assert cart.summary().discount == 2_500


@pytest.mark.regression
def test_flat_code_stops_applying_when_the_cart_drops_below_its_minimum(signed_in, shop_user):
    put_in_cart(shop_user.api, [("Coffee Mug", 8)])           # exactly Rs. 2000.00
    shop_user.api.apply_code("FLAT500")
    cart = signed_in.cart.load()
    assert cart.summary().discount == 50_000
    before = cart.renders()
    cart.set_quantity("Coffee Mug", 7)
    cart.wait_for_render(before)
    cart.wait_for_exact_text(
        cart.CODE_MESSAGE, "Code FLAT500 no longer applies: subtotal is below Rs. 2000.00")
    summary = cart.summary()
    assert (summary.subtotal, summary.discount) == (175_000, 0)


def test_shipping_is_written_as_free_or_as_a_price(signed_in, shop_user):
    cart = signed_in.cart
    put_in_cart(shop_user.api, [("Spiral Notebook", 1)])
    assert cart.load().shipping_text() == "Rs. 49.00"
    put_in_cart(shop_user.api, [("Desk Lamp", 1)])
    assert cart.load().shipping_text() == "Free"


def test_the_discount_is_shown_with_a_minus_sign_and_zero_without_a_code(cart_with_a_mug):
    cart = cart_with_a_mug
    assert cart.discount_text() == "Rs. 0.00"
    cart.apply_code("SAVE10")
    cart.wait_for_exact_text(cart.DISCOUNT, "- Rs. 25.00")


def test_the_code_box_is_emptied_once_a_code_is_applied(cart_with_a_mug):
    cart = cart_with_a_mug
    cart.apply_code("SAVE10")
    assert cart.code_field_value() == ""
