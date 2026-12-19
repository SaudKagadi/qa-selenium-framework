from __future__ import annotations

from dataclasses import dataclass
from typing import List

from selenium.webdriver.common.by import By

from framework.builders import parse_rupees
from .base_page import BasePage, by_testid


@dataclass(frozen=True)
class OrderRow:
    order_id: int
    units: int
    total_cents: int


class OrdersPage(BasePage):
    PATH = "/orders"
    EMPTY = by_testid("no-orders")
    TABLE = by_testid("orders-table")
    ROWS = by_testid("order-row")

    def load(self) -> "OrdersPage":
        self.open(self.PATH)
        self.until(lambda d: self.is_visible(self.EMPTY, 0.1) or self.is_visible(self.TABLE, 0.1),
                   "the orders page never finished loading")
        return self

    def rows(self) -> List[OrderRow]:
        result = []
        for row in self.all(self.ROWS):
            def part(testid: str) -> str:
                return row.find_element(By.CSS_SELECTOR, f"[data-testid='{testid}']").text
            result.append(OrderRow(int(part("order-number").lstrip("#")), int(part("order-units")),
                                   parse_rupees(part("order-total"))))
        return result

    def is_empty(self) -> bool:
        return self.is_visible(self.EMPTY, timeout=self.wait_seconds)

    def view(self, order_id: int) -> None:
        row = self.visible((By.CSS_SELECTOR, f"[data-testid='order-row'][data-order-id='{order_id}']"))
        row.find_element(By.LINK_TEXT, "View").click()
        self.wait_for_path("/confirmation")


class TermsPage(BasePage):
    HEADING = (By.TAG_NAME, "h1")

    def heading(self) -> str:
        return self.text_of(self.HEADING)
