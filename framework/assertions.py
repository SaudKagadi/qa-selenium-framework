"""Assertion helpers that explain themselves when they fail."""
from __future__ import annotations

import requests


def describe(response: requests.Response) -> str:
    return f"{response.request.method} {response.url} -> {response.status_code}: {response.text[:300]}"


def assert_status(response: requests.Response, expected: int) -> None:
    assert response.status_code == expected, f"expected HTTP {expected}, got {describe(response)}"


def assert_detail(response: requests.Response, expected_status: int, expected_message: str) -> None:
    assert_status(response, expected_status)
    assert response.json()["detail"] == expected_message
