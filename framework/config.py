"""Settings for the test run, read from environment variables.

Nothing here is secret. Every value has a default that works on a normal laptop.

HEADLESS            "1" (default) runs Chrome without a window. "0" shows it.
CHROMEDRIVER_PATH   Optional. Path to a chromedriver that matches the installed
                    Chrome. When it is not set, Selenium Manager (part of
                    Selenium) finds or downloads the right driver by itself.
CHROME_BINARY       Optional. Path to a Chrome or Chromium program to use.
WAIT_SECONDS        How long an explicit wait lasts before it gives up (default 10).
SLOW_MO_SECONDS     Optional pause after every click, to watch a demo.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in ("0", "false", "no", "")


@dataclass(frozen=True)
class Settings:
    headless: bool
    chromedriver_path: Optional[str]
    chrome_binary: Optional[str]
    wait_seconds: float
    slow_mo_seconds: float


def load_settings() -> Settings:
    return Settings(
        headless=_flag("HEADLESS", True),
        chromedriver_path=os.environ.get("CHROMEDRIVER_PATH") or None,
        chrome_binary=os.environ.get("CHROME_BINARY") or None,
        wait_seconds=float(os.environ.get("WAIT_SECONDS", "10")),
        slow_mo_seconds=float(os.environ.get("SLOW_MO_SECONDS", "0")),
    )
