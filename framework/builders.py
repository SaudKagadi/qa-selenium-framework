"""Test data builders. Everything generated is unique, so tests never collide
and never need to clean up."""
from __future__ import annotations

import secrets
import string
import uuid
from typing import Any, Dict

VALID_PASSWORD = "Passw0rd!"


def unique_suffix() -> str:
    return uuid.uuid4().hex[:10]


def unique_username(prefix: str = "qa") -> str:
    return f"{prefix}_{unique_suffix()}"


def random_username(length: int) -> str:
    """A random lowercase letters-and-digits name of exactly this length."""
    alphabet = string.ascii_lowercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def product_payload(**overrides: Any) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "name": f"QA item {unique_suffix()}",
        "category": "QA",
        "price_cents": 10_000,
        "stock": 100,
    }
    payload.update(overrides)
    return payload


def checkout_form(**overrides: Any) -> Dict[str, Any]:
    form: Dict[str, Any] = {
        "full_name": "Asha Rao",
        "address": "12 Marine Drive, Mumbai",
        "postcode": "400020",
        "card_number": "4111 1111 1111 1111",
    }
    form.update(overrides)
    return form


def rupees(cents: int) -> str:
    """12345 -> 'Rs. 123.45' (the way the page prints money)."""
    return f"Rs. {cents // 100}.{cents % 100:02d}"


def parse_rupees(text: str) -> int:
    """'Rs. 123.45' or '- Rs. 10.00' -> cents (negative for a leading '-')."""
    cleaned = text.strip()
    sign = -1 if cleaned.startswith("-") else 1
    cleaned = cleaned.lstrip("- ").replace("Rs.", "").strip()
    whole, _, fraction = cleaned.partition(".")
    return sign * (int(whole) * 100 + int(fraction or 0))
