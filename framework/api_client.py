"""HTTP client for the QA Shop API. One instance = one logged-in (or not) person.

Methods return the raw requests.Response so each test decides what to assert,
including the status code. Every call is logged; pytest shows the log when a
test fails.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger("framework.api")


class ApiClient:
    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()
        self._session.trust_env = False  # never use a proxy configured on the machine
        # Open a fresh connection for every call. The server closes idle keep-alive connections after
        # a few seconds, and a long-lived client (such as the admin one) would then fail with
        # "Remote end closed connection" on its next call. Found in a random-order run.
        self._session.headers["Connection"] = "close"

    def close(self) -> None:
        self._session.close()

    def request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        url = f"{self.base_url}{path}"
        logger.info("-> %s %s %s", method, url, kwargs.get("json", ""))
        response = self._session.request(
            method, url, timeout=self.timeout, allow_redirects=False, **kwargs
        )
        logger.info("<- %s: %s", response.status_code, response.text[:400])
        return response

    @property
    def session_token(self) -> Optional[str]:
        return self._session.cookies.get("session")

    # health and account
    def health(self): return self.request("GET", "/health")
    def register(self, username, password): return self.request("POST", "/api/register", json={"username": username, "password": password})
    def login(self, username, password): return self.request("POST", "/api/login", json={"username": username, "password": password})
    def logout(self): return self.request("POST", "/api/logout")
    def me(self): return self.request("GET", "/api/me")

    # catalog
    def products(self, **params): return self.request("GET", "/api/products", params=params)
    def create_product(self, payload: Dict[str, Any]): return self.request("POST", "/api/admin/products", json=payload)

    # cart
    def cart(self): return self.request("GET", "/api/cart")
    def add_to_cart(self, product_id, quantity=1): return self.request("POST", "/api/cart/items", json={"product_id": product_id, "quantity": quantity})
    def set_quantity(self, product_id, quantity): return self.request("PATCH", f"/api/cart/items/{product_id}", json={"quantity": quantity})
    def remove_item(self, product_id): return self.request("DELETE", f"/api/cart/items/{product_id}")
    def apply_code(self, code): return self.request("POST", "/api/cart/code", json={"code": code})
    def remove_code(self): return self.request("DELETE", "/api/cart/code")

    # checkout and orders
    def checkout(self, payload: Dict[str, Any]): return self.request("POST", "/api/checkout", json=payload)
    def orders(self): return self.request("GET", "/api/orders")
    def order(self, order_id): return self.request("GET", f"/api/orders/{order_id}")

    # raw access for pages and odd requests
    def get(self, path: str, **kwargs): return self.request("GET", path, **kwargs)
