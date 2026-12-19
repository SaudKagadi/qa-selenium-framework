from __future__ import annotations

from selenium.webdriver.common.by import By

from .base_page import BasePage, by_testid


class CheckoutPage(BasePage):
    PATH = "/checkout"
    EMPTY = by_testid("empty-cart")
    FULL_NAME = (By.ID, "full-name")
    ADDRESS = (By.ID, "address")
    POSTCODE = (By.ID, "postcode")
    CARD = (By.ID, "card")
    TERMS = (By.ID, "terms")
    TERMS_LINK = (By.LINK_TEXT, "terms and conditions")
    PLACE_ORDER = (By.ID, "place-order")
    MESSAGE = by_testid("checkout-message")
    ORDER_TOTAL = by_testid("order-total")

    def load(self) -> "CheckoutPage":
        self.open(self.PATH)
        self.until(lambda d: self.is_visible(self.EMPTY, 0.1) or self.is_visible(self.PLACE_ORDER, 0.1),
                   "the checkout page never finished loading")
        return self

    def fill(self, full_name: str, address: str, postcode: str, card_number: str) -> None:
        self.type_into(self.FULL_NAME, full_name)
        self.type_into(self.ADDRESS, address)
        self.type_into(self.POSTCODE, postcode)
        self.type_into(self.CARD, card_number)

    def accept_terms(self, accept: bool = True) -> None:
        box = self.visible(self.TERMS)
        if box.is_selected() != accept:
            box.click()

    def place_order(self) -> None:
        self.click(self.PLACE_ORDER)

    def pay(self, full_name: str, address: str, postcode: str, card_number: str, accept_terms: bool = True) -> None:
        self.fill(full_name, address, postcode, card_number)
        self.accept_terms(accept_terms)
        self.place_order()

    def message(self) -> str:
        return self.wait_for_non_empty_text(self.MESSAGE)

    def order_total_text(self) -> str:
        return self.text_of(self.ORDER_TOTAL)

    def is_empty(self) -> bool:
        return self.is_visible(self.EMPTY, timeout=self.wait_seconds)

    def open_terms_in_new_tab(self) -> str:
        """Click the terms link, switch to the tab it opens and return the first tab's handle."""
        original = self.driver.current_window_handle
        before = set(self.driver.window_handles)
        self.click(self.TERMS_LINK)
        self.until(lambda d: len(d.window_handles) == len(before) + 1, "no new tab opened")
        new_handle = (set(self.driver.window_handles) - before).pop()
        self.driver.switch_to.window(new_handle)
        return original

    def tab_count(self) -> int:
        return len(self.driver.window_handles)
