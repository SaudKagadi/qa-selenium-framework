"""Shared fixtures.

* `server`   one private copy of the shop per pytest worker (fresh database)
* `db`       read-only SQL access to that database
* `driver`   a new Chrome browser for each test (so no test inherits cookies)
* `ui`       page objects that share that browser
* `shop_user`  a brand-new customer account, already logged in through the API
* `make_product` creates a product with a unique name through the admin API
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterator, List

import pytest
from selenium.webdriver.remote.webdriver import WebDriver

from framework.api_client import ApiClient
from framework.assertions import assert_status
from framework.builders import VALID_PASSWORD, product_payload, unique_username
from framework.config import Settings, load_settings
from framework.db_client import DbClient
from framework.driver_factory import create_driver
from framework.server import ServerInfo, running_api
from pages.cart_page import CartPage
from pages.checkout_page import CheckoutPage
from pages.confirmation_page import ConfirmationPage
from pages.login_page import LoginPage
from pages.orders_page import OrdersPage, TermsPage
from pages.register_page import RegisterPage
from pages.shop_page import ShopPage

REPORTS = Path(__file__).resolve().parents[1] / "reports"


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--headed", action="store_true", default=False,
                     help="show the Chrome window instead of running it in the background")
    parser.addoption("--slow-mo", action="store", default="0",
                     help="seconds to pause after every click (for demos)")


@pytest.fixture(scope="session")
def settings(request: pytest.FixtureRequest) -> Settings:
    base = load_settings()
    headed = request.config.getoption("--headed")
    slow = float(request.config.getoption("--slow-mo"))
    return Settings(
        headless=False if headed else base.headless,
        chromedriver_path=base.chromedriver_path,
        chrome_binary=base.chrome_binary,
        wait_seconds=base.wait_seconds,
        slow_mo_seconds=slow or base.slow_mo_seconds,
    )


# ------------------------------------------------------------ servers and data

@pytest.fixture(scope="session")
def server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[ServerInfo]:
    with running_api(tmp_path_factory.mktemp("shop")) as info:
        yield info


@pytest.fixture(scope="session")
def db(server: ServerInfo) -> Iterator[DbClient]:
    client = DbClient(server.db_path)
    yield client
    client.close()


@pytest.fixture(scope="session")
def admin_api(server: ServerInfo) -> Iterator[ApiClient]:
    """Logged in as the built-in admin. Never used to test failed logins."""
    client = ApiClient(server.base_url)
    assert_status(client.login("admin", "Admin#1234"), 200)
    yield client
    client.close()


@dataclass
class User:
    username: str
    password: str
    api: ApiClient

    @property
    def id(self) -> int:  # filled by the db fixture when needed
        raise NotImplementedError


@pytest.fixture
def api(server: ServerInfo) -> Iterator[ApiClient]:
    """A client that is not logged in."""
    client = ApiClient(server.base_url)
    yield client
    client.close()


@pytest.fixture
def shop_user(server: ServerInfo) -> Iterator[User]:
    client = ApiClient(server.base_url)
    username = unique_username()
    assert_status(client.register(username, VALID_PASSWORD), 201)
    yield User(username, VALID_PASSWORD, client)
    client.close()


@pytest.fixture
def user_id(db: DbClient, shop_user: User) -> int:
    return db.scalar("SELECT id FROM users WHERE username = ?", (shop_user.username,))


@pytest.fixture
def make_product(admin_api: ApiClient) -> Callable[..., Dict]:
    def make(**overrides) -> Dict:
        response = admin_api.create_product(product_payload(**overrides))
        assert_status(response, 201)
        return response.json()

    return make


# --------------------------------------------------------------------- browser

@pytest.fixture
def driver(settings: Settings) -> Iterator[WebDriver]:
    browser = create_driver(settings)
    yield browser
    browser.quit()


@pytest.fixture
def new_driver(settings: Settings) -> Iterator[Callable[[], WebDriver]]:
    """For the rare test that needs a second browser."""
    created: List[WebDriver] = []

    def make() -> WebDriver:
        browser = create_driver(settings)
        created.append(browser)
        return browser

    yield make
    for browser in created:
        browser.quit()


class Pages:
    """All page objects, sharing one browser."""

    def __init__(self, driver: WebDriver, base_url: str, settings: Settings) -> None:
        args = (driver, base_url, settings.wait_seconds, settings.slow_mo_seconds)
        self.driver = driver
        self.base_url = base_url
        self.login = LoginPage(*args)
        self.register = RegisterPage(*args)
        self.shop = ShopPage(*args)
        self.cart = CartPage(*args)
        self.checkout = CheckoutPage(*args)
        self.confirmation = ConfirmationPage(*args)
        self.orders = OrdersPage(*args)
        self.terms = TermsPage(*args)

    def sign_in(self, user: User) -> None:
        """Put the user's session cookie into the browser.

        This skips the login form, which has its own tests, so that the other
        tests start fast and do not depend on the login page working."""
        self.driver.get(f"{self.base_url}/terms")   # any public page: a cookie needs a page on the site
        self.driver.add_cookie({"name": "session", "value": user.api.session_token,
                                "path": "/", "httpOnly": True})


@pytest.fixture
def ui(driver: WebDriver, server: ServerInfo, settings: Settings) -> Pages:
    return Pages(driver, server.base_url, settings)


# --------------------------------------------------- evidence when a test fails

def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)[:120]


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or report.passed:
        return
    browser = item.funcargs.get("driver")
    if browser is None:
        return
    folder = REPORTS / "failures"
    folder.mkdir(parents=True, exist_ok=True)
    stem = _safe(item.nodeid)
    try:
        browser.save_screenshot(str(folder / f"{stem}.png"))
        (folder / f"{stem}.html").write_text(browser.page_source, encoding="utf-8")
        console = "\n".join(f"{e['level']}: {e['message']}" for e in browser.get_log("browser"))
        (folder / f"{stem}.console.txt").write_text(f"url: {browser.current_url}\n{console}\n", encoding="utf-8")
        report.sections.append(("browser evidence", f"saved in reports/failures/{stem}.*"))
    except Exception as error:  # the browser may already be gone; never hide the real failure
        report.sections.append(("browser evidence", f"could not be saved: {error}"))
