from __future__ import annotations

from dataclasses import dataclass
from typing import List

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import Select

from framework.builders import parse_rupees
from .base_page import BasePage, by_testid


def xpath_literal(text: str) -> str:
    """Quote text for an XPath expression, even if it contains quote marks."""
    if "'" not in text:
        return f"'{text}'"
    if '"' not in text:
        return f'"{text}"'
    parts = text.split("'")
    return "concat(" + ", \"'\", ".join(f"'{p}'" for p in parts) + ")"


@dataclass(frozen=True)
class Card:
    name: str
    category: str
    price_cents: int
    stock_label: str
    can_add: bool
    price_text: str = ""     # exactly as written on the page, e.g. "Rs. 1234.56"


class ShopPage(BasePage):
    PATH = "/shop"
    SEARCH = (By.ID, "search")
    SEARCH_BUTTON = (By.ID, "search-button")
    SORT = (By.ID, "sort")
    LIST = (By.ID, "product-list")
    CARDS = by_testid("product-card")
    RESULT_COUNT = by_testid("result-count")
    NO_RESULTS = by_testid("no-results")
    MESSAGE = by_testid("shop-message")

    def load(self) -> "ShopPage":
        self.open(self.PATH)
        self.wait_for_render(after=0)
        return self

    # --------------------------------------------------------- redraw sync
    def renders(self) -> int:
        return int(self.present(self.LIST).get_attribute("data-renders") or 0)

    def wait_for_render(self, after: int) -> None:
        """Wait until the product list has been drawn more than `after` times."""
        self.until(lambda d: int(d.find_element(*self.LIST).get_attribute("data-renders") or 0) > after,
                   "the product list was not redrawn")

    # ------------------------------------------------------------- actions
    def search_for(self, text: str) -> None:
        before = self.renders()
        self.type_into(self.SEARCH, text)
        self.click(self.SEARCH_BUTTON)
        self.wait_for_render(before)

    def sort_by(self, visible_text: str) -> None:
        before = self.renders()
        Select(self.visible(self.SORT)).select_by_visible_text(visible_text)
        self.wait_for_render(before)

    def card_element(self, name: str) -> WebElement:
        xpath = (f"//li[@data-testid='product-card'][.//*[@data-testid='product-name' "
                 f"and normalize-space(.)={xpath_literal(name)}]]")
        return self.visible((By.XPATH, xpath))

    def add_to_cart(self, name: str) -> str:
        """Click Add to cart and return the message the page shows."""
        card = self.card_element(name)
        card.find_element(By.CSS_SELECTOR, "[data-testid='add-to-cart']").click()
        return self.wait_for_non_empty_text(self.MESSAGE)

    # --------------------------------------------------------------- facts
    def cards(self) -> List[Card]:
        found = []
        for li in self.all(self.CARDS):
            def part(testid: str) -> str:
                return li.find_element(By.CSS_SELECTOR, f"[data-testid='{testid}']").text
            button = li.find_element(By.CSS_SELECTOR, "[data-testid='add-to-cart']")
            found.append(Card(part("product-name"), part("product-category"),
                              parse_rupees(part("product-price")), part("stock-label"),
                              button.is_enabled(), part("product-price")))
        return found

    def card(self, name: str) -> Card:
        for card in self.cards():
            if card.name == name:
                return card
        raise AssertionError(f"no product card named {name!r}")

    def names(self) -> List[str]:
        return [c.name for c in self.cards()]

    def result_count_text(self) -> str:
        return self.text_of(self.RESULT_COUNT)

    def no_results_text(self) -> str:
        return self.wait_for_non_empty_text(self.NO_RESULTS)
