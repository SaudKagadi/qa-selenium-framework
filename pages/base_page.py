"""Base class for every Page Object: all the Selenium details live here.

Rules used throughout:
* Explicit waits only (WebDriverWait + expected_conditions). No time.sleep, except the optional demo pause (slow_mo).
* A page object offers actions ("add_to_cart") and facts ("cart_count"), never
  raw Selenium calls, so tests read like a description of what a person does.
"""
from __future__ import annotations

import time
from typing import Callable, List, Tuple, TypeVar

from selenium.common.exceptions import NoAlertPresentException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

Locator = Tuple[str, str]
T = TypeVar("T")


def by_testid(value: str) -> Locator:
    return (By.CSS_SELECTOR, f"[data-testid='{value}']")


class BasePage:
    def __init__(self, driver: WebDriver, base_url: str, wait_seconds: float = 10.0, slow_mo: float = 0.0) -> None:
        self.driver = driver
        self.base_url = base_url.rstrip("/")
        self.wait_seconds = wait_seconds
        self.slow_mo = slow_mo

    # ----------------------------------------------------------- waiting
    def wait(self, timeout: float | None = None) -> WebDriverWait:
        return WebDriverWait(self.driver, timeout or self.wait_seconds)

    def until(self, condition: Callable[[WebDriver], T], message: str = "", timeout: float | None = None) -> T:
        return self.wait(timeout).until(condition, message)

    # ----------------------------------------------------------- finding
    def visible(self, locator: Locator) -> WebElement:
        return self.until(EC.visibility_of_element_located(locator), f"{locator} not visible")

    def present(self, locator: Locator) -> WebElement:
        return self.until(EC.presence_of_element_located(locator), f"{locator} not in the page")

    def all(self, locator: Locator) -> List[WebElement]:
        """All matching elements right now (may be empty). Does not wait."""
        return self.driver.find_elements(*locator)

    def is_visible(self, locator: Locator, timeout: float = 0.5) -> bool:
        try:
            self.wait(timeout).until(EC.visibility_of_element_located(locator))
            return True
        except TimeoutException:
            return False

    def is_hidden(self, locator: Locator) -> bool:
        """Waits until the element is gone or invisible."""
        try:
            self.until(EC.invisibility_of_element_located(locator))
            return True
        except TimeoutException:
            return False

    # ----------------------------------------------------------- acting
    def click(self, locator: Locator) -> None:
        self.until(EC.element_to_be_clickable(locator), f"{locator} not clickable").click()
        self._pause()

    def type_into(self, locator: Locator, text: str) -> None:
        field = self.visible(locator)
        field.clear()
        if text:
            field.send_keys(text)

    def text_of(self, locator: Locator) -> str:
        return self.visible(locator).text

    def wait_for_text(self, locator: Locator, expected: str) -> None:
        self.until(EC.text_to_be_present_in_element(locator, expected), f"{locator} never showed {expected!r}")

    def wait_for_exact_text(self, locator: Locator, expected: str) -> None:
        def matches(driver: WebDriver) -> bool:
            found = driver.find_elements(*locator)
            return bool(found) and found[0].text == expected

        self.until(matches, f"{locator} never had exactly {expected!r}")

    def wait_for_non_empty_text(self, locator: Locator) -> str:
        def filled(driver: WebDriver):
            found = driver.find_elements(*locator)
            return found[0].text if found and found[0].text else False

        return self.until(filled, f"{locator} stayed empty")

    def _pause(self) -> None:
        if self.slow_mo:
            time.sleep(self.slow_mo)

    # ----------------------------------------------------------- browser
    def open(self, path: str) -> None:
        self.driver.get(f"{self.base_url}{path}")

    def wait_for_path(self, path: str) -> None:
        """Wait until the browser is on this path (ignoring the query string)."""
        self.until(lambda d: d.execute_script("return window.location.pathname") == path,
                   f"browser never reached {path}")

    @property
    def current_path(self) -> str:
        return self.driver.execute_script("return window.location.pathname")

    @property
    def current_query(self) -> str:
        return self.driver.execute_script("return window.location.search")

    # ----------------------------------------------------------- alerts
    def accept_alert(self) -> str:
        alert = self.until(EC.alert_is_present(), "no browser dialog appeared")
        text = alert.text
        alert.accept()
        return text

    def dismiss_alert(self) -> str:
        alert = self.until(EC.alert_is_present(), "no browser dialog appeared")
        text = alert.text
        alert.dismiss()
        return text

    def alert_present(self) -> bool:
        try:
            self.driver.switch_to.alert
            return True
        except NoAlertPresentException:
            return False

    # ------------------------------------------------------ nav (all logged-in pages)
    LINK_SHOP = (By.LINK_TEXT, "Shop")
    LINK_ORDERS = (By.LINK_TEXT, "My orders")
    LINK_CART = (By.PARTIAL_LINK_TEXT, "Cart")
    BUTTON_LOGOUT = (By.ID, "logout")
    CART_COUNT = by_testid("cart-count")
    WHO = by_testid("who")

    def cart_count(self) -> int:
        return int(self.visible(self.CART_COUNT).text)

    def wait_for_cart_count(self, expected: int) -> None:
        self.wait_for_exact_text(self.CART_COUNT, str(expected))

    def logged_in_as(self) -> str:
        return self.wait_for_non_empty_text(self.WHO)

    def log_out(self) -> None:
        self.click(self.BUTTON_LOGOUT)
        self.wait_for_path("/login")
