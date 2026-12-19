"""Shop page: catalog, search, sorting, stock labels, adding to the cart."""
import pytest

from framework.builders import rupees, unique_suffix
from framework.data_loader import cases, load_csv

pytestmark = pytest.mark.ui

SEED_NAMES = {
    "Python Crash Course", "SQL Cookbook", "Software Testing Basics", "Spiral Notebook", "Gel Pen Pack",
    "Desk Lamp", "USB Keyboard", "Wireless Mouse", "Laptop Stand", "Sticky Notes",
    "Limited Edition Planner", "Last Copy Atlas", "Steel Ruler", "Coffee Mug",
}


@pytest.fixture
def shop(ui, shop_user):
    ui.sign_in(shop_user)
    return ui.shop.load()


@pytest.mark.smoke
def test_catalog_shows_every_product_with_the_database_price(shop, db):
    cards = shop.cards()
    shown = {(c.name, c.category, c.price_cents) for c in cards}
    stored = {(r["name"], r["category"], r["price_cents"])
              for r in db.all("SELECT name, category, price_cents FROM products")}
    assert shown == stored
    assert SEED_NAMES <= {c.name for c in cards}
    assert shop.result_count_text() == f"{len(cards)} products"


@pytest.mark.data_driven
@pytest.mark.parametrize("case", cases(load_csv("search_cases.csv")))
def test_search_cases(shop, case):
    shop.search_for(case["query"])
    expected = [n for n in case["expected"].split("|") if n]
    assert sorted(shop.names()) == sorted(expected)
    if expected:
        assert shop.result_count_text() == (f"{len(expected)} products" if len(expected) != 1 else "1 product")
    else:
        assert shop.no_results_text() == f'No products match "{case["query"].strip()}"'
        assert shop.result_count_text() == "0 products"
    assert not shop.alert_present()


def test_clearing_the_search_shows_everything_again(shop):
    shop.search_for("notebook")
    assert shop.names() == ["Spiral Notebook"]
    shop.search_for("")
    assert SEED_NAMES <= set(shop.names())


@pytest.mark.parametrize("label, key, descending", [
    ("Price: low to high", lambda c: c.price_cents, False),
    ("Price: high to low", lambda c: c.price_cents, True),
    ("Name", lambda c: c.name.lower(), False),
])
def test_sorting(shop, label, key, descending):
    if label == "Name":
        shop.sort_by("Price: low to high")      # leave the default first, so the next change is a real change
    shop.sort_by(label)
    values = [key(c) for c in shop.cards()]
    assert len(values) >= 14
    assert values == sorted(values, reverse=descending)


@pytest.mark.boundary
@pytest.mark.parametrize("stock, label, can_add", [
    (0, "Out of stock", False),
    (1, "Only 1 left", True),
    (5, "Only 5 left", True),
    (6, "In stock", True),
])
def test_stock_label_and_button(shop, make_product, stock, label, can_add):
    product = make_product(stock=stock)
    shop.load()
    card = shop.card(product["name"])
    assert (card.stock_label, card.can_add) == (label, can_add)


def test_price_is_shown_with_two_decimals(shop, make_product):
    product = make_product(price_cents=123456)
    shop.load()
    assert shop.card(product["name"]).price_text == "Rs. 1234.56"


@pytest.mark.smoke
def test_adding_to_the_cart_updates_message_and_badge(shop, make_product):
    product = make_product()
    shop.load()
    assert shop.add_to_cart(product["name"]) == f"Added {product['name']} to your cart"
    shop.wait_for_cart_count(1)
    shop.add_to_cart(product["name"])
    shop.wait_for_cart_count(2)


@pytest.mark.negative
def test_cannot_add_more_than_is_in_stock(shop, make_product):
    product = make_product(stock=1)
    shop.load()
    shop.add_to_cart(product["name"])
    shop.wait_for_cart_count(1)
    assert shop.add_to_cart(product["name"]) == "Only 1 in stock"
    assert shop.cart_count() == 1


@pytest.mark.negative
@pytest.mark.boundary
def test_cannot_put_an_eleventh_copy_in_the_cart(shop, make_product):
    product = make_product(stock=50)
    shop.load()
    for expected_count in range(1, 11):
        shop.add_to_cart(product["name"])
        shop.wait_for_cart_count(expected_count)
    assert shop.add_to_cart(product["name"]) == "You can buy at most 10 of one item"
    assert shop.cart_count() == 10


@pytest.mark.security
def test_product_names_with_markup_are_shown_as_plain_text(shop, make_product):
    name = f"<img src=x onerror=alert(1)>{unique_suffix()}"
    make_product(name=name)
    shop.load()
    assert name in shop.names()
    assert shop.all(("css selector", "img[src='x']")) == []
    assert not shop.alert_present()
