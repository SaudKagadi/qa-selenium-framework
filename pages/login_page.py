from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from .base_page import BasePage, by_testid


class LoginPage(BasePage):
    PATH = "/login"
    USERNAME = (By.ID, "username")
    PASSWORD = (By.ID, "password")
    SUBMIT = (By.ID, "login-button")
    MESSAGE = by_testid("login-message")
    CREATE_ACCOUNT = (By.LINK_TEXT, "Create an account")

    def load(self, query: str = "") -> "LoginPage":
        self.open(self.PATH + query)
        self.visible(self.SUBMIT)
        return self

    def fill(self, username: str, password: str) -> None:
        self.type_into(self.USERNAME, username)
        self.type_into(self.PASSWORD, password)

    def log_in(self, username: str, password: str) -> None:
        self.fill(username, password)
        self.click(self.SUBMIT)

    def log_in_with_enter_key(self, username: str, password: str) -> None:
        self.fill(username, password)
        self.visible(self.PASSWORD).send_keys(Keys.ENTER)

    def message(self) -> str:
        """The error text, once the page has shown one."""
        return self.wait_for_non_empty_text(self.MESSAGE)

    def password_field_type(self) -> str:
        return self.visible(self.PASSWORD).get_attribute("type")

    def go_to_register(self) -> None:
        self.click(self.CREATE_ACCOUNT)
        self.wait_for_path("/register")
