from __future__ import annotations

from dataclasses import dataclass
from typing import List

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement

from framework.builders import parse_rupees
from .base_page import BasePage, by_testid
from .shop_page import xpath_literal


@dataclass(frozen=True)
class CartLine:
    name: str
    unit_price_cents: int
    quantity: int
    line_total_cents: int


@dataclass(frozen=True)
class Summary:
    subtotal: int
    discount: int      # shown as a negative number on the page; kept positive here
    shipping: int
    total: int


class CartPage(BasePage):
    PATH = "/cart"
    EMPTY = by_testid("empty-cart")
    TABLE = by_testid("cart-table")
    BODY = (By.ID, "cart-body")
    ROWS = by_testid("cart-row")
    MESSAGE = by_testid("cart-message")
    CODE_FIELD = (By.ID, "code")
    APPLY = (By.ID, "apply-code")
    REMOVE_CODE = (By.ID, "remove-code")
    CODE_MESSAGE = by_testid("code-message")
    SUBTOTAL = by_testid("subtotal")
    DISCOUNT = by_testid("discount")
    SHIPPING = by_testid("shipping")
    TOTAL = by_testid("total")
    CHECKOUT = (By.ID, "to-checkout")

    def load(self) -> "CartPage":
        self.open(self.PATH)
        # either the empty message or the table is shown once the cart has loaded
        self.until(lambda d: self.is_visible(self.EMPTY, 0.1) or self.is_visible(self.TABLE, 0.1),
                   "the cart page never finished loading")
        return self

    def renders(self) -> int:
        found = self.all(self.BODY)
        return int(found[0].get_attribute("data-renders") or 0) if found else 0

    def wait_for_render(self, after: int) -> None:
        self.until(lambda d: self.renders() > after, "the cart was not redrawn")

    # ---------------------------------------------------------------- rows
    def row_element(self, name: str) -> WebElement:
        xpath = (f"//tr[@data-testid='cart-row'][.//*[@data-testid='cart-name' "
                 f"and normalize-space(.)={xpath_literal(name)}]]")
        return self.visible((By.XPATH, xpath))

    def lines(self) -> List[CartLine]:
        result = []
        for row in self.all(self.ROWS):
            def part(testid: str) -> WebElement:
                return row.find_element(By.CSS_SELECTOR, f"[data-testid='{testid}']")
            result.append(CartLine(
                part("cart-name").text,
                parse_rupees(part("cart-unit-price").text),
                int(part("cart-quantity").get_attribute("value")),
                parse_rupees(part("cart-line-total").text),
            ))
        return result

    def is_empty(self) -> bool:
        return self.is_visible(self.EMPTY, timeout=self.wait_seconds)

    # ------------------------------------------------------------- actions
    def set_quantity(self, name: str, quantity: str | int) -> None:
        row = self.row_element(name)
        field = row.find_element(By.CSS_SELECTOR, "[data-testid='cart-quantity']")
        field.clear()
        if str(quantity) != "":
            field.send_keys(str(quantity))
        row.find_element(By.CSS_SELECTOR, "[data-testid='cart-update']").click()

    def remove(self, name: str, confirm: bool = True) -> str:
        """Click Remove, answer the browser's confirm box, return the question asked."""
        self.row_element(name).find_element(By.CSS_SELECTOR, "[data-testid='cart-remove']").click()
        return self.accept_alert() if confirm else self.dismiss_alert()

    def apply_code(self, code: str) -> str:
        self.type_into(self.CODE_FIELD, code)
        self.click(self.APPLY)
        return self.wait_for_non_empty_text(self.CODE_MESSAGE)

    def clear_code(self) -> None:
        self.click(self.REMOVE_CODE)
        self.wait_for_exact_text(self.CODE_MESSAGE, "Code removed")

    def go_to_checkout(self) -> None:
        self.click(self.CHECKOUT)
        self.wait_for_path("/checkout")

    # --------------------------------------------------------------- facts
    def message(self) -> str:
        return self.wait_for_non_empty_text(self.MESSAGE)

    def summary(self) -> Summary:
        self.wait_for_non_empty_text(self.TOTAL)
        shipping_text = self.text_of(self.SHIPPING)
        return Summary(
            subtotal=parse_rupees(self.text_of(self.SUBTOTAL)),
            discount=abs(parse_rupees(self.text_of(self.DISCOUNT))),
            shipping=0 if shipping_text == "Free" else parse_rupees(shipping_text),
            total=parse_rupees(self.text_of(self.TOTAL)),
        )

    def wait_for_total(self, expected_text: str) -> None:
        self.wait_for_exact_text(self.TOTAL, expected_text)

    def code_message_text(self) -> str:
        return self.text_of(self.CODE_MESSAGE)

    def code_field_value(self) -> str:
        return self.visible(self.CODE_FIELD).get_attribute("value")

    def shipping_text(self) -> str:
        return self.text_of(self.SHIPPING)

    def discount_text(self) -> str:
        return self.text_of(self.DISCOUNT)

    def remove_code_visible(self) -> bool:
        return self.is_visible(self.REMOVE_CODE)
