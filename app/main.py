"""QA Shop: the system under test.

A small web shop (login, catalog, cart, discount codes, checkout, order history)
written for this project so that every rule is known and can be tested.
All money values are whole cents.
"""
from __future__ import annotations

import re
import secrets
from pathlib import Path
from urllib.parse import quote
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from . import db

STATIC_DIR = Path(__file__).resolve().parent / "static"
SESSION_COOKIE = "session"

MAX_LINE_QUANTITY = 10
LOCK_AFTER_FAILURES = 3
FREE_SHIPPING_FROM_CENTS = 100_000      # Rs. 1000.00 after discount
SHIPPING_CENTS = 4_900                  # Rs. 49.00
FLAT_CODE_MINIMUM_CENTS = 200_000       # Rs. 2000.00
FLAT_CODE_DISCOUNT_CENTS = 50_000       # Rs. 500.00

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
POSTCODE_RE = re.compile(r"^[1-9][0-9]{5}$")
PASSWORD_RULE = "Password must be 8-64 characters with at least one letter and one digit"

SESSIONS: Dict[str, int] = {}

app = FastAPI(title="QA Shop", docs_url=None, redoc_url=None)
db.init_db()


class Body(BaseModel):
    """Accepts any JSON object. Each endpoint checks its own fields so that the
    error messages are written for people, not generated."""

    model_config = ConfigDict(extra="allow")


@app.exception_handler(RequestValidationError)
async def invalid_request(_: Request, __: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": "Request body must be a JSON object"})


def fail(status: int, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail=message)


def money(cents: int) -> str:
    return f"Rs. {cents // 100}.{cents % 100:02d}"


# ------------------------------------------------------------------ helpers

def as_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise fail(422, f"{label} must be a whole number")
    return value


def as_text(value: Any, label: str) -> str:
    if not isinstance(value, str):
        raise fail(422, f"{label} is required")
    return value


def current_user(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    user_id = SESSIONS.get(token or "")
    if user_id is None:
        return None
    with db.read() as conn:
        return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def require_user(request: Request):
    user = current_user(request)
    if user is None:
        raise fail(401, "Not logged in")
    return user


def start_session(response: Response, user_id: int) -> None:
    token = secrets.token_urlsafe(24)
    SESSIONS[token] = user_id
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", path="/")


# ------------------------------------------------------------------ account

def clean_username(raw: Any) -> str:
    return as_text(raw, "Username").strip().lower()


@app.post("/api/register", status_code=201)
def register(body: Body, response: Response):
    data = body.model_dump()
    username = as_text(data.get("username"), "Username").strip()
    password = as_text(data.get("password"), "Password")
    if not USERNAME_RE.match(username):
        raise fail(422, "Username must be 3-20 letters, digits or underscores")
    if not (8 <= len(password) <= 64 and re.search(r"[A-Za-z]", password) and re.search(r"[0-9]", password)):
        raise fail(422, PASSWORD_RULE)
    username = username.lower()
    with db.write() as conn:
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            raise fail(409, "Username is already taken")
        cur = conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, db.hash_password(password)),
        )
        user_id = cur.lastrowid
    start_session(response, user_id)
    return {"username": username}


@app.post("/api/login")
def login(body: Body, response: Response):
    data = body.model_dump()
    username = clean_username(data.get("username"))
    password = as_text(data.get("password"), "Password")
    if username == "":
        raise fail(422, "Username is required")
    if password == "":
        raise fail(422, "Password is required")
    with db.write() as conn:
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user is None:
            raise fail(401, "Invalid username or password")
        if user["locked"]:
            raise fail(423, "Account locked after 3 failed attempts")
        if db.verify_password(password, user["password_hash"]):
            conn.execute("UPDATE users SET failed_attempts = 0 WHERE id = ?", (user["id"],))
        else:
            attempts = user["failed_attempts"] + 1
            locked = 1 if attempts >= LOCK_AFTER_FAILURES else 0
            conn.execute(
                "UPDATE users SET failed_attempts = ?, locked = ? WHERE id = ?",
                (attempts, locked, user["id"]),
            )
            user = None
            lock_now = bool(locked)
    if user is None:
        if lock_now:
            # the failed attempt must stay recorded, so raise after the commit
            raise fail(423, "Account locked after 3 failed attempts")
        raise fail(401, "Invalid username or password")
    start_session(response, user["id"])
    return {"username": user["username"], "role": user["role"]}


@app.post("/api/logout")
def logout(request: Request, response: Response):
    SESSIONS.pop(request.cookies.get(SESSION_COOKIE) or "", None)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/api/me")
def me(request: Request):
    user = require_user(request)
    return {"username": user["username"], "role": user["role"]}


# ----------------------------------------------------------------- products

SORTS = {
    "name": "name COLLATE NOCASE, id",
    "price_asc": "price_cents, id",
    "price_desc": "price_cents DESC, id",
}


def product_row(row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "price_cents": row["price_cents"],
        "stock": row["stock"],
    }


@app.get("/api/products")
def list_products(q: str = "", sort: str = "name"):
    if sort not in SORTS:
        raise fail(422, "sort must be name, price_asc or price_desc")
    if len(q) > 50:
        raise fail(422, "Search text must be at most 50 characters")
    term = q.strip().lower()
    with db.read() as conn:
        rows = conn.execute(
            f"SELECT * FROM products WHERE ? = '' OR instr(lower(name), ?) > 0 ORDER BY {SORTS[sort]}",
            (term, term),
        ).fetchall()
    return {"items": [product_row(r) for r in rows], "total": len(rows)}


@app.post("/api/admin/products", status_code=201)
def create_product(request: Request, body: Body):
    user = require_user(request)
    if user["role"] != "admin":
        raise fail(403, "Admins only")
    data = body.model_dump()
    name = as_text(data.get("name"), "Name").strip()
    category = as_text(data.get("category", "General"), "Category").strip()
    price = as_int(data.get("price_cents"), "Price")
    stock = as_int(data.get("stock"), "Stock")
    if not 1 <= len(name) <= 100:
        raise fail(422, "Name must be 1-100 characters")
    if not 1 <= len(category) <= 40:
        raise fail(422, "Category must be 1-40 characters")
    if not 1 <= price <= 10_000_000:
        raise fail(422, "Price must be between 1 and 10000000 cents")
    if not 0 <= stock <= 100_000:
        raise fail(422, "Stock must be between 0 and 100000")
    with db.write() as conn:
        cur = conn.execute(
            "INSERT INTO products (name, category, price_cents, stock) VALUES (?, ?, ?, ?)",
            (name, category, price, stock),
        )
        row = conn.execute("SELECT * FROM products WHERE id = ?", (cur.lastrowid,)).fetchone()
    return product_row(row)


# --------------------------------------------------------------------- cart

def pricing(subtotal: int, code: Optional[str]):
    """(discount, shipping, warning) for a subtotal and an applied code."""
    discount, warning = 0, None
    if code == "SAVE10":
        discount = subtotal // 10
    elif code == "FLAT500":
        if subtotal >= FLAT_CODE_MINIMUM_CENTS:
            discount = FLAT_CODE_DISCOUNT_CENTS
        else:
            warning = f"Code FLAT500 no longer applies: subtotal is below {money(FLAT_CODE_MINIMUM_CENTS)}"
    discount = min(discount, subtotal)
    after = subtotal - discount
    shipping = 0 if subtotal == 0 or after >= FREE_SHIPPING_FROM_CENTS else SHIPPING_CENTS
    return discount, shipping, warning


def cart_view(conn, user_id: int) -> Dict[str, Any]:
    rows = conn.execute(
        "SELECT p.id, p.name, p.price_cents, p.stock, c.quantity FROM cart_items c "
        "JOIN products p ON p.id = c.product_id WHERE c.user_id = ? ORDER BY c.rowid",
        (user_id,),
    ).fetchall()
    cart = conn.execute("SELECT code FROM carts WHERE user_id = ?", (user_id,)).fetchone()
    code = cart["code"] if cart else None
    items = [
        {
            "product_id": r["id"],
            "name": r["name"],
            "unit_price_cents": r["price_cents"],
            "quantity": r["quantity"],
            "line_total_cents": r["price_cents"] * r["quantity"],
            "stock": r["stock"],
        }
        for r in rows
    ]
    subtotal = sum(i["line_total_cents"] for i in items)
    discount, shipping, warning = pricing(subtotal, code)
    return {
        "items": items,
        "item_count": sum(i["quantity"] for i in items),
        "subtotal_cents": subtotal,
        "discount_cents": discount,
        "shipping_cents": shipping,
        "total_cents": subtotal - discount + shipping,
        "code": code,
        "code_warning": warning,
    }


@app.get("/api/cart")
def get_cart(request: Request):
    user = require_user(request)
    with db.read() as conn:
        return cart_view(conn, user["id"])


@app.post("/api/cart/items")
def add_to_cart(request: Request, body: Body):
    user = require_user(request)
    data = body.model_dump()
    product_id = as_int(data.get("product_id"), "Product")
    quantity = as_int(data.get("quantity"), "Quantity")
    if not 1 <= quantity <= MAX_LINE_QUANTITY:
        raise fail(422, f"Quantity must be between 1 and {MAX_LINE_QUANTITY}")
    with db.write() as conn:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if product is None:
            raise fail(404, "Product not found")
        if product["stock"] == 0:
            raise fail(409, "Out of stock")
        line = conn.execute(
            "SELECT quantity FROM cart_items WHERE user_id = ? AND product_id = ?",
            (user["id"], product_id),
        ).fetchone()
        wanted = quantity + (line["quantity"] if line else 0)
        if wanted > MAX_LINE_QUANTITY:
            raise fail(409, f"You can buy at most {MAX_LINE_QUANTITY} of one item")
        if wanted > product["stock"]:
            raise fail(409, f"Only {product['stock']} in stock")
        conn.execute(
            "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, ?) "
            "ON CONFLICT (user_id, product_id) DO UPDATE SET quantity = excluded.quantity",
            (user["id"], product_id, wanted),
        )
        return cart_view(conn, user["id"])


@app.patch("/api/cart/items/{product_id}")
def change_quantity(product_id: int, request: Request, body: Body):
    user = require_user(request)
    quantity = as_int(body.model_dump().get("quantity"), "Quantity")
    if not 0 <= quantity <= MAX_LINE_QUANTITY:
        raise fail(422, f"Quantity must be between 0 and {MAX_LINE_QUANTITY}")
    with db.write() as conn:
        line = conn.execute(
            "SELECT 1 FROM cart_items WHERE user_id = ? AND product_id = ?", (user["id"], product_id)
        ).fetchone()
        if line is None:
            raise fail(404, "Item is not in the cart")
        if quantity == 0:
            conn.execute(
                "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?", (user["id"], product_id)
            )
        else:
            stock = conn.execute("SELECT stock FROM products WHERE id = ?", (product_id,)).fetchone()["stock"]
            if quantity > stock:
                raise fail(409, f"Only {stock} in stock")
            conn.execute(
                "UPDATE cart_items SET quantity = ? WHERE user_id = ? AND product_id = ?",
                (quantity, user["id"], product_id),
            )
        return cart_view(conn, user["id"])


@app.delete("/api/cart/items/{product_id}")
def remove_from_cart(product_id: int, request: Request):
    user = require_user(request)
    with db.write() as conn:
        cur = conn.execute(
            "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?", (user["id"], product_id)
        )
        if cur.rowcount == 0:
            raise fail(404, "Item is not in the cart")
        return cart_view(conn, user["id"])


@app.post("/api/cart/code")
def apply_code(request: Request, body: Body):
    user = require_user(request)
    code = as_text(body.model_dump().get("code"), "Code").strip().upper()
    if code == "":
        raise fail(422, "Enter a discount code")
    with db.write() as conn:
        view = cart_view(conn, user["id"])
        if view["subtotal_cents"] == 0:
            raise fail(409, "Cart is empty")
        if code == "EXPIRED20":
            raise fail(422, "Code has expired")
        if code not in ("SAVE10", "FLAT500"):
            raise fail(422, "Invalid code")
        if code == "FLAT500" and view["subtotal_cents"] < FLAT_CODE_MINIMUM_CENTS:
            raise fail(422, f"Code FLAT500 needs a subtotal of at least {money(FLAT_CODE_MINIMUM_CENTS)}")
        conn.execute(
            "INSERT INTO carts (user_id, code) VALUES (?, ?) "
            "ON CONFLICT (user_id) DO UPDATE SET code = excluded.code",
            (user["id"], code),
        )
        return cart_view(conn, user["id"])


@app.delete("/api/cart/code")
def remove_code(request: Request):
    user = require_user(request)
    with db.write() as conn:
        conn.execute("UPDATE carts SET code = NULL WHERE user_id = ?", (user["id"],))
        return cart_view(conn, user["id"])


# ----------------------------------------------------------------- checkout

@app.post("/api/checkout", status_code=201)
def checkout(request: Request, body: Body):
    user = require_user(request)
    data = body.model_dump()
    full_name = as_text(data.get("full_name"), "Full name").strip()
    address = as_text(data.get("address"), "Address").strip()
    postcode = as_text(data.get("postcode"), "Postcode").strip()
    card = as_text(data.get("card_number"), "Card number").replace(" ", "")
    if not 2 <= len(full_name) <= 60:
        raise fail(422, "Full name must be 2-60 characters")
    if not 5 <= len(address) <= 120:
        raise fail(422, "Address must be 5-120 characters")
    if not POSTCODE_RE.match(postcode):
        raise fail(422, "Postcode must be 6 digits and not start with 0")
    if not re.fullmatch(r"[0-9]{16}", card):
        raise fail(422, "Card number must be 16 digits")

    with db.write() as conn:
        view = cart_view(conn, user["id"])
        if not view["items"]:
            raise fail(409, "Cart is empty")
        for item in view["items"]:
            if item["quantity"] > item["stock"]:
                raise fail(409, f"Not enough stock for {item['name']}")
        if card.endswith("0000"):
            raise fail(402, "Payment declined")
        cur = conn.execute(
            "INSERT INTO orders (user_id, status, subtotal_cents, discount_cents, shipping_cents, "
            "total_cents, code, full_name, address, postcode) VALUES (?, 'PLACED', ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                user["id"], view["subtotal_cents"], view["discount_cents"], view["shipping_cents"],
                view["total_cents"], view["code"], full_name, address, postcode,
            ),
        )
        order_id = cur.lastrowid
        for item in view["items"]:
            conn.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price_cents) VALUES (?, ?, ?, ?)",
                (order_id, item["product_id"], item["quantity"], item["unit_price_cents"]),
            )
            conn.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ?", (item["quantity"], item["product_id"])
            )
        conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user["id"],))
        conn.execute("UPDATE carts SET code = NULL WHERE user_id = ?", (user["id"],))
    return {"order_id": order_id, "total_cents": view["total_cents"]}


def order_view(conn, order) -> Dict[str, Any]:
    items = conn.execute(
        "SELECT i.product_id, p.name, i.quantity, i.unit_price_cents FROM order_items i "
        "JOIN products p ON p.id = i.product_id WHERE i.order_id = ? ORDER BY i.id",
        (order["id"],),
    ).fetchall()
    return {
        "id": order["id"],
        "status": order["status"],
        "subtotal_cents": order["subtotal_cents"],
        "discount_cents": order["discount_cents"],
        "shipping_cents": order["shipping_cents"],
        "total_cents": order["total_cents"],
        "code": order["code"],
        "full_name": order["full_name"],
        "address": order["address"],
        "postcode": order["postcode"],
        "items": [dict(i) for i in items],
    }


@app.get("/api/orders")
def list_orders(request: Request):
    user = require_user(request)
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC", (user["id"],)
        ).fetchall()
        return {"items": [order_view(conn, r) for r in rows]}


@app.get("/api/orders/{order_id}")
def get_order(order_id: int, request: Request):
    user = require_user(request)
    with db.read() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user["id"])
        ).fetchone()
        if row is None:
            raise fail(404, "Order not found")
        return order_view(conn, row)


@app.get("/health")
def health():
    return {"status": "ok"}


# -------------------------------------------------------------------- pages

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def page(name: str, request: Request, protected: bool):
    if protected and current_user(request) is None:
        target = request.url.path
        if request.url.query:
            target += "?" + request.url.query
        return RedirectResponse(f"/login?next={quote(target, safe='')}", status_code=303)
    return FileResponse(STATIC_DIR / name)


@app.get("/", include_in_schema=False)
def home(request: Request):
    return RedirectResponse("/shop" if current_user(request) else "/login", status_code=303)


@app.get("/login", include_in_schema=False)
def login_page(request: Request):
    return page("login.html", request, protected=False)


@app.get("/register", include_in_schema=False)
def register_page(request: Request):
    return page("register.html", request, protected=False)


@app.get("/terms", include_in_schema=False)
def terms_page(request: Request):
    return page("terms.html", request, protected=False)


@app.get("/shop", include_in_schema=False)
def shop_page(request: Request):
    return page("shop.html", request, protected=True)


@app.get("/cart", include_in_schema=False)
def cart_page(request: Request):
    return page("cart.html", request, protected=True)


@app.get("/checkout", include_in_schema=False)
def checkout_page(request: Request):
    return page("checkout.html", request, protected=True)


@app.get("/orders", include_in_schema=False)
def orders_page(request: Request):
    return page("orders.html", request, protected=True)


@app.get("/confirmation", include_in_schema=False)
def confirmation_page(request: Request):
    return page("confirmation.html", request, protected=True)
