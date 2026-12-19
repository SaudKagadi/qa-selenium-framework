"""Create a Chrome browser for one test."""
from __future__ import annotations

import os

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.remote.webdriver import WebDriver

from .config import Settings


def _running_as_root() -> bool:
    geteuid = getattr(os, "geteuid", None)  # does not exist on Windows
    return bool(geteuid and geteuid() == 0)


def create_driver(settings: Settings) -> WebDriver:
    options = Options()
    if settings.headless:
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1280,900")
    options.add_argument("--disable-dev-shm-usage")        # avoids crashes in small containers and CI
    options.add_argument("--disable-search-engine-choice-screen")
    options.add_argument("--disable-background-networking")
    options.add_argument("--no-first-run")
    if _running_as_root():
        options.add_argument("--no-sandbox")               # Chrome refuses to start as root otherwise
    if settings.chrome_binary:
        options.binary_location = settings.chrome_binary
    # no "save password?" bubble and no translate bar: they can cover the page
    options.add_experimental_option(
        "prefs",
        {"credentials_enable_service": False, "profile.password_manager_enabled": False,
         "profile.password_manager_leak_detection": False},
    )
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    # lets a test read what the page wrote to the browser console
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})

    service = Service(executable_path=settings.chromedriver_path) if settings.chromedriver_path else Service()
    driver = webdriver.Chrome(service=service, options=options)
    # Explicit waits only. An implicit wait is NOT set: mixing both makes
    # waiting times unpredictable and hides slow pages.
    driver.implicitly_wait(0)
    driver.set_page_load_timeout(30)
    return driver
