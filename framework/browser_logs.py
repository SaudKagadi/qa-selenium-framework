"""What the page wrote to the browser console while a test ran."""
from __future__ import annotations

from typing import List

from selenium.webdriver.remote.webdriver import WebDriver


def severe_messages(driver: WebDriver) -> List[str]:
    """Console entries of level SEVERE (JavaScript errors, failed requests) since the last call."""
    return [f"{entry['message']}" for entry in driver.get_log("browser") if entry["level"] == "SEVERE"]
