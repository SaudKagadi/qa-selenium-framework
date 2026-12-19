from __future__ import annotations

from typing import List, Tuple

from selenium.webdriver.common.by import By

from framework.builders import parse_rupees
from .base_page import BasePage, by_testid


class ConfirmationPage(BasePage):
    PATH = "/confirmation"
    HEADING = by_testid("confirmation-heading")
    MESSAGE = by_testid("confirmation-message")
    ORDER_NUMBER = by_testid("confirmation-order-number")
    SHIP_TO = by_testid("ship-to")
    ITEMS = by_testid("confirmation-item")
    SUBTOTAL = by_testid("confirmation-subtotal")
    DISCOUNT = by_testid("confirmation-discount")
    SHIPPING = by_testid("confirmation-shipping")
    TOTAL = by_testid("confirmation-total")

    def load(self, order_id: int | str) -> "ConfirmationPage":
        self.open(f"{self.PATH}?order={order_id}")
        return self

    def wait_until_shown(self) -> None:
        self.wait_for_exact_text(self.HEADING, "Thank you for your order")

    def order_id(self) -> int:
        return int(self.wait_for_non_empty_text(self.ORDER_NUMBER).lstrip("#"))

    def error_message(self) -> str:
        return self.wait_for_non_empty_text(self.MESSAGE)

    def items(self) -> List[Tuple[str, int, int]]:
        rows = []
        for row in self.all(self.ITEMS):
            cells = [c.text for c in row.find_elements(By.TAG_NAME, "td")]
            rows.append((cells[0], int(cells[1]), parse_rupees(cells[2])))
        return rows

    def ship_to(self) -> str:
        return self.text_of(self.SHIP_TO)

    def total_text(self) -> str:
        return self.text_of(self.TOTAL)

    def totals(self) -> Tuple[int, int, int, int]:
        shipping = self.text_of(self.SHIPPING)
        return (
            parse_rupees(self.text_of(self.SUBTOTAL)),
            abs(parse_rupees(self.text_of(self.DISCOUNT))),
            0 if shipping == "Free" else parse_rupees(shipping),
            parse_rupees(self.text_of(self.TOTAL)),
        )
