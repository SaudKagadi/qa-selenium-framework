"""Check that the test suite can actually fail.

For each entry below, the script copies the project to a temporary folder,
breaks one thing in the page's JavaScript or the API's code, runs the test suite
and reports whether at least one test failed ("CAUGHT") or all tests still
passed ("SURVIVED"). For a caught bug it prints the first test that failed, so
you can see that the right test noticed.

A survivor is either a gap in the tests or a change nobody can observe from
outside. The entries marked "expected to survive" are the second kind, and the
reason is part of the description.

Usage:
    python tools/inject_bugs.py            run every bug (slow: a few minutes per bug)
    python tools/inject_bugs.py --check    only check that every text to replace exists exactly once
    python tools/inject_bugs.py --only 3 7 run only the numbered bugs
Exit code: 0 when every result matches what is expected, otherwise 1.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]

# (file, original text, broken text, description, expected to be caught?)
BUGS = [
    # ---- web pages (JavaScript) ----
    ("app/static/common.js", 'const rest = String(cents % 100).padStart(2, "0");',
     "const rest = String(cents % 100);",
     "money is shown with one decimal digit when the paise are a multiple of 10 (Rs. 549.0)", True),
    ("app/static/common.js", 'next.startsWith("/") && !next.startsWith("//") && ',
     'next.startsWith("/") && ',
     "login accepts //evil.example as the next page (open redirect)", True),
    ("app/static/common.js", ' && !next.includes("\\\\")', "",
     "login accepts a backslash in the next page (/\\evil.example is an open redirect in some browsers)", True),
    ("app/static/common.js", "td.textContent = text;", "td.innerHTML = text;",
     "table cells insert server text as HTML (cross-site scripting through a product name)", True),
    ("app/static/shop.js", "  element.textContent = text;\n  parent.appendChild(element);",
     "  element.innerHTML = text;\n  parent.appendChild(element);",
     "product cards insert the product name as HTML", True),
    ("app/static/shop.js", "const LOW_STOCK_FROM = 5;", "const LOW_STOCK_FROM = 4;",
     "'Only N left' starts at 4 instead of 5", True),
    ("app/static/shop.js", 'button.dataset.testid = "add-to-cart";\n    button.disabled = product.stock === 0;',
     'button.dataset.testid = "add-to-cart";\n    button.disabled = false;',
     "the Add to cart button is enabled for out-of-stock products", True),
    ("app/static/shop.js", '    $("cart-count").textContent = String(result.body.item_count);\n', "",
     "the cart badge is not updated after adding a product", True),
    ("app/static/cart.js", '    await load();   // the box must show what the cart really holds, not the rejected number\n', "",
     "after a rejected quantity the box still shows the rejected number", True),
    ("app/static/cart.js", "  if (!window.confirm(`Remove ${item.name} from your cart?`)) { return; }\n", "",
     "Remove ignores the confirm box (cancelling still removes the item)", True),
    ("app/static/cart.js", '$("shipping").textContent = cart.shipping_cents === 0 ? "Free" : formatMoney(cart.shipping_cents);',
     '$("shipping").textContent = formatMoney(cart.shipping_cents);',
     "free shipping is shown as Rs. 0.00 instead of Free", True),
    ("app/static/cart.js", "cart.discount_cents > 0 ? `- ${formatMoney(cart.discount_cents)}` : formatMoney(0);",
     "cart.discount_cents > 0 ? formatMoney(cart.discount_cents) : formatMoney(0);",
     "the discount is shown without its minus sign", True),
    ("app/static/cart.js", '  $("remove-code").hidden = !cart.code;', '  $("remove-code").hidden = false;',
     "the Remove code button is always visible, even with no code applied", True),
    ("app/static/cart.js", '    $("code").value = "";\n    render(result.body);',
     "    render(result.body);",
     "the code box keeps the code after it was applied", True),
    ("app/static/checkout.js", '  if (!$("terms").checked) {', "  if (false) {",
     "the terms and conditions checkbox is not enforced", True),
    ("app/static/checkout.js", "  setMessage(\"checkout-message\", errorText(result), \"error\");\n  button.disabled = false;",
     "  setMessage(\"checkout-message\", errorText(result), \"error\");",
     "the Place order button stays disabled after a rejected order, so the person cannot correct and retry", True),
    ("app/static/checkout.js", "  const button = $(\"place-order\");\n  if (button.disabled) { return; }\n",
     "  const button = $(\"place-order\");\n",
     "double-submit guard removed from the checkout form "
     "(expected to survive: the button is disabled by the first submit, and a second click on a disabled button sends nothing)",
     False),
    ("app/static/login.js", 'safeNext() || "/shop"', '"/shop"',
     "login ignores the page the person wanted and always goes to /shop", True),
    ("app/static/register.js", '  if ($("password").value !== $("confirm").value) {', "  if (false) {",
     "the 'Passwords do not match' check is removed", True),
    ("app/static/shop.html", "<title>Shop - QA Shop</title>", "<title>Shop</title>",
     "page title changed (expected to survive: no test checks the browser tab title)", False),
    # ---- API ----
    ("app/main.py", "LOCK_AFTER_FAILURES = 3", "LOCK_AFTER_FAILURES = 4",
     "API: the account locks after 4 failed logins instead of 3", True),
    ("app/main.py", "FREE_SHIPPING_FROM_CENTS = 100_000", "FREE_SHIPPING_FROM_CENTS = 100_001",
     "API: free shipping starts one paisa too late", True),
    ("app/main.py", "after >= FREE_SHIPPING_FROM_CENTS", "subtotal >= FREE_SHIPPING_FROM_CENTS",
     "API: free shipping is decided before the discount instead of after", True),
    ("app/main.py", "SHIPPING_CENTS = 4_900", "SHIPPING_CENTS = 5_000",
     "API: shipping costs Rs. 50 instead of Rs. 49", True),
    ("app/main.py", "FLAT_CODE_MINIMUM_CENTS = 200_000", "FLAT_CODE_MINIMUM_CENTS = 200_001",
     "API: FLAT500 needs one paisa more than Rs. 2000", True),
    ("app/main.py", "discount = subtotal // 10", "discount = (subtotal + 9) // 10",
     "API: SAVE10 rounds the discount up instead of down", True),
    ("app/main.py", "    discount = min(discount, subtotal)\n", "",
     "API: the discount is no longer capped at the subtotal "
     "(expected to survive: SAVE10 is 10% and FLAT500 needs Rs. 2000, so no code can exceed the subtotal)", False),
    ("app/main.py", 'if wanted > product["stock"]:', 'if wanted >= product["stock"]:',
     "API: cannot add the last item in stock (off by one)", True),
    ("app/main.py", '        if product["stock"] == 0:\n            raise fail(409, "Out of stock")\n', "",
     "API: out-of-stock products give 'Only 0 in stock' instead of 'Out of stock'", True),
    ("app/main.py", '"UPDATE products SET stock = stock - ? WHERE id = ?", (item["quantity"], item["product_id"])',
     '"UPDATE products SET stock = stock - 0 * ? WHERE id = ?", (item["quantity"], item["product_id"])',
     "API: placing an order does not reduce stock", True),
    ("app/main.py", '        conn.execute("UPDATE carts SET code = NULL WHERE user_id = ?", (user["id"],))\n    return {"order_id"',
     '    return {"order_id"',
     "API: the discount code stays on the cart after checkout", True),
    ("app/main.py", '        conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user["id"],))\n        conn.execute("UPDATE carts',
     '        conn.execute("UPDATE carts',
     "API: the cart is not emptied after checkout", True),
    ("app/main.py", 'if card.endswith("0000"):', "if False:",
     "API: cards ending in 0000 are no longer declined", True),
    ("app/main.py", '                view["total_cents"], view["code"], full_name, address, postcode,',
     '                view["subtotal_cents"], view["code"], full_name, address, postcode,',
     "API: the stored order total leaves out discount and shipping", True),
    ("app/main.py", 'httponly=True', 'httponly=False',
     "API: the session cookie can be read by page scripts", True),
    ("app/main.py", '"SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user["id"])',
     '"SELECT * FROM orders WHERE id = ? AND ? > 0", (order_id, user["id"])',
     "API: any logged-in user can read anybody's order", True),
    ("app/main.py", '    SESSIONS.pop(request.cookies.get(SESSION_COOKIE) or "", None)\n', "",
     "API: logging out does not end the session on the server", True),
    ("app/main.py", 'if user is None:\n            raise fail(401, "Invalid username or password")',
     'if user is None:\n            raise fail(401, "No such user")',
     "API: unknown usernames get a different message from wrong passwords", True),
    ("app/main.py", "instr(lower(name), ?) > 0", "instr(name, ?) > 0",
     "API: product search is case-sensitive", True),
    ("app/main.py", "USERNAME_RE = re.compile(r\"^[A-Za-z0-9_]{3,20}$\")", "USERNAME_RE = re.compile(r\"^[A-Za-z0-9_]{3,21}$\")",
     "API: usernames of 21 characters are accepted", True),
    ("app/main.py", 'POSTCODE_RE = re.compile(r"^[1-9][0-9]{5}$")', 'POSTCODE_RE = re.compile(r"^[0-9]{6}$")',
     "API: postcodes may start with 0", True),
    ("app/main.py", "if not 5 <= len(address) <= 120:", "if not 4 <= len(address) <= 120:",
     "API: addresses of 4 characters are accepted", True),
    ("app/main.py", '"price_desc": "price_cents DESC, id",', '"price_desc": "price_cents, id",',
     "API: 'price high to low' sorts low to high", True),
    ("app/main.py", "if not 0 <= quantity <= MAX_LINE_QUANTITY:", "if not 1 <= quantity <= MAX_LINE_QUANTITY:",
     "API: setting a quantity of 0 (remove) is refused", True),
    ("app/main.py", 're.search(r"[0-9]", password)', 're.search(r"\\d", password)',
     "API: a password whose only digit is an Arabic-Indic digit is accepted", True),
    ("app/main.py", 're.fullmatch(r"[0-9]{16}", card)', 're.fullmatch(r"\\d{16}", card)',
     "API: a card number written in Arabic-Indic digits is accepted", True),
]


def run_suite(project: Path) -> tuple[bool, Optional[str]]:
    """Return (all tests passed, first failing test or reason)."""
    env = {k: v for k, v in os.environ.items()
           if k not in {"API_BASE_URL", "DB_PATH", "PYTEST_XDIST_WORKER"}}
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-x", "-n", "4", "--no-header", "-p", "no:cacheprovider"],
            cwd=project, capture_output=True, text=True, timeout=900, env=env,
        )
    except subprocess.TimeoutExpired:
        return False, "the test run hung (timed out after 900 s)"
    if result.returncode == 0:
        return True, None
    for line in result.stdout.splitlines():
        if line.startswith(("FAILED ", "ERROR ")):
            return False, line.split(" - ")[0]
    return False, f"pytest exited with code {result.returncode}"


def check_snippets() -> int:
    problems = 0
    for number, (relative, original, _broken, description, _expected) in enumerate(BUGS, 1):
        count = (ROOT / relative).read_text(encoding="utf-8").count(original)
        if count != 1:
            print(f"ERROR  #{number} {description}\n       text to replace found {count} times in {relative}")
            problems += 1
    print(f"{len(BUGS)} bugs checked, {problems} problem(s).")
    return 1 if problems else 0


def main() -> int:
    args = sys.argv[1:]
    if "--check" in args:
        return check_snippets()
    selected = None
    if "--only" in args:
        selected = {int(n) for n in args[args.index("--only") + 1:]}

    baseline_passed, detail = run_suite(ROOT)
    if not baseline_passed:
        print(f"The unmodified suite does not pass ({detail}); fix that first.")
        return 1

    problems = 0
    ran = 0
    with tempfile.TemporaryDirectory() as tmp:
        for number, (relative, original, broken, description, should_catch) in enumerate(BUGS, 1):
            if selected is not None and number not in selected:
                continue
            ran += 1
            project = Path(tmp) / "project"
            if project.exists():
                shutil.rmtree(project)
            shutil.copytree(
                ROOT, project,
                ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", ".venv", "venv", "reports"),
            )
            target = project / relative
            source = target.read_text(encoding="utf-8")
            if source.count(original) != 1:
                print(f"ERROR      #{number} {description}\n           text to replace found "
                      f"{source.count(original)} times in {relative}", flush=True)
                problems += 1
                continue
            target.write_text(source.replace(original, broken), encoding="utf-8")
            passed, first_failure = run_suite(project)
            caught = not passed
            if caught == should_catch:
                label = "CAUGHT    " if caught else "SURVIVED  "
            else:
                label = "MISSED    " if should_catch else "UNEXPECTED"
                problems += 1
            print(f"{label} #{number} {description}", flush=True)
            if caught:
                print(f"           first failure: {first_failure}", flush=True)

    expected = sum(1 for bug in BUGS if bug[4])
    if selected is None:
        print(f"\n{len(BUGS)} bugs injected, {expected} expected to be caught, "
              f"{len(BUGS) - expected} expected to survive, {problems} unexpected result(s).")
    else:
        print(f"\n{ran} selected bug(s) run, {problems} unexpected result(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
