"""Small helpers shared by several test files."""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Dict, List, Tuple

from framework.api_client import ApiClient
from framework.assertions import assert_status
from framework.builders import random_username
from framework.db_client import DbClient

_UNIQUE = re.compile(r"\{unique:(\d+)\}")


def fill_unique_names(text: str, db: DbClient) -> str:
    """Replace {unique:N} with a new name of N characters that no account uses yet."""
    def pick(match: re.Match) -> str:
        length = int(match.group(1))
        while True:
            candidate = random_username(length)
            if db.scalar("SELECT COUNT(*) FROM users WHERE username = ?", (candidate,)) == 0:
                return candidate

    return _UNIQUE.sub(pick, text)


def cents(rupees_value) -> int:
    """An Excel amount such as 1048.9 -> 104890 (exact, no floating point drift)."""
    return int((Decimal(str(rupees_value)) * 100).to_integral_value())


def parse_items(text: str) -> List[Tuple[str, int]]:
    """'Sticky Notes x1; Coffee Mug x8' -> [('Sticky Notes', 1), ('Coffee Mug', 8)]"""
    result = []
    for part in text.split(";"):
        name, _, quantity = part.strip().rpartition(" x")
        result.append((name, int(quantity)))
    return result


def put_in_cart(api: ApiClient, items: List[Tuple[str, int]]) -> None:
    """Add products (by name) to the cart through the API."""
    listing = api.products().json()["items"]
    by_name: Dict[str, int] = {p["name"]: p["id"] for p in listing}
    for name, quantity in items:
        assert_status(api.add_to_cart(by_name[name], quantity), 200)
