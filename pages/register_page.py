from __future__ import annotations

from selenium.webdriver.common.by import By

from .base_page import BasePage, by_testid


class RegisterPage(BasePage):
    PATH = "/register"
    USERNAME = (By.ID, "username")
    PASSWORD = (By.ID, "password")
    CONFIRM = (By.ID, "confirm")
    SUBMIT = (By.ID, "register-button")
    MESSAGE = by_testid("register-message")

    def load(self) -> "RegisterPage":
        self.open(self.PATH)
        self.visible(self.SUBMIT)
        return self

    def register(self, username: str, password: str, confirm: str | None = None) -> None:
        self.type_into(self.USERNAME, username)
        self.type_into(self.PASSWORD, password)
        self.type_into(self.CONFIRM, password if confirm is None else confirm)
        self.click(self.SUBMIT)

    def message(self) -> str:
        return self.wait_for_non_empty_text(self.MESSAGE)
