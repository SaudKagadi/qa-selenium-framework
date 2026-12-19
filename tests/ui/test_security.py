"""Access control and input safety, seen from the browser."""
from urllib.parse import quote

import pytest

from framework.browser_logs import severe_messages
from framework.builders import unique_suffix
from framework.data_loader import cases, load_csv

pytestmark = [pytest.mark.ui, pytest.mark.security]


@pytest.mark.parametrize("path", ["/shop", "/cart", "/checkout", "/orders", "/confirmation?order=1"])
def test_protected_pages_send_visitors_to_the_login_page(ui, path):
    ui.login.open(path)
    ui.login.wait_for_path("/login")
    assert ui.login.current_query == f"?next={quote(path, safe='')}"


@pytest.mark.data_driven
@pytest.mark.parametrize("case", cases(load_csv("next_cases.csv")))
def test_where_login_sends_the_person_next(ui, server, shop_user, case):
    ui.login.load(f"?next={quote(case['next'], safe='')}")
    ui.login.log_in(shop_user.username, shop_user.password)
    ui.login.wait_for_path(case["expected_path"])
    assert ui.login.driver.current_url.startswith(server.base_url), "login must never leave this site"


def test_visitor_is_taken_to_the_page_they_wanted_after_login(ui, shop_user):
    ui.login.open("/cart")
    ui.login.wait_for_path("/login")
    ui.login.log_in(shop_user.username, shop_user.password)
    ui.login.wait_for_path("/cart")


def test_session_cookie_cannot_be_read_by_scripts(ui, shop_user):
    ui.login.load()
    ui.login.log_in(shop_user.username, shop_user.password)
    ui.login.wait_for_path("/shop")
    cookie = ui.driver.get_cookie("session")
    assert cookie["httpOnly"] is True
    assert cookie.get("sameSite") == "Lax"
    assert ui.driver.execute_script("return document.cookie") == ""


def test_logging_out_ends_the_session_everywhere(ui, shop_user):
    ui.sign_in(shop_user)
    ui.shop.load()
    assert shop_user.api.me().status_code == 200
    ui.shop.log_out()
    assert shop_user.api.me().status_code == 401, "the old session must stop working on the server"
    ui.shop.open("/shop")
    ui.shop.wait_for_path("/login")


def test_product_names_with_markup_stay_text_in_the_cart(ui, shop_user, make_product):
    name = f"<b>bold</b><img src=x onerror=alert(1)>{unique_suffix()}"
    item = make_product(name=name)
    shop_user.api.add_to_cart(item["id"])
    ui.sign_in(shop_user)
    cart = ui.cart.load()
    assert cart.lines()[0].name == name
    assert cart.all(("css selector", "img[src='x']")) == []
    assert not cart.alert_present()


@pytest.mark.regression
def test_no_page_writes_errors_to_the_browser_console(ui, shop_user):
    problems = {}
    for path in ["/login", "/register", "/terms"]:
        ui.login.open(path)
        ui.login.wait_for_path(path)
        problems[path] = severe_messages(ui.driver)
    ui.sign_in(shop_user)
    for path, page in [("/shop", ui.shop), ("/cart", ui.cart), ("/checkout", ui.checkout), ("/orders", ui.orders)]:
        page.load()           # each load() waits until the page has drawn its data
        problems[path] = severe_messages(ui.driver)
    assert {k: v for k, v in problems.items() if v} == {}
