# QA Selenium Framework (UI + API + database)

An automated test framework in Python that drives a small online shop in a real Chrome browser with **Selenium**, and checks that the API and the SQL database agree with what the pages show.

The system under test is **QA Shop**, which I built for this project: HTML and JavaScript pages, a FastAPI REST API and a SQLite database. I built it so there are real login rules, discount rules, a confirm box, a second browser tab and a database to test.

**212 tests · Python · Selenium 4 · pytest · Page Object Model · data-driven (CSV and Excel) · SQL (SQLite) · GitHub Actions**

## What it checks

| Set | Tests | What it does |
|---|---|---|
| UI (`tests/ui`) | 161 | Register, login and lockout, protected pages, search and sort, cart quantities, discount codes and free-shipping rules, checkout validation, orders, markup in product names, browser console errors |
| UI + API + DB (`tests/hybrid`) | 9 | Act in the browser, then compare the API response and the database rows. Also: two browsers with separate carts, extreme prices, a SQL integrity check of the orders in the test database |
| API (`tests/api`) | 42 | Direct HTTP tests with `requests`: validation, status codes, lockout, ownership of orders, cart limits, shipping and rounding boundaries |

By label (a test can carry several): 10 smoke, 3 regression, 54 negative, 24 boundary, 23 security, 92 data-driven. 170 carry `ui` (the 9 hybrid tests carry it too), 9 `hybrid`, 42 `api`.

Things worth looking at:

- **Page Object Model.** `pages/` holds the locators. Tests read like `ui.cart.set_quantity("Desk Lamp", 3)`. Locators use ids, `data-testid` and link text, never styling classes. A few tests call the driver directly for things a page does not own (switching tabs, reading the cookie, double-click) and two use a CSS selector to check that no image was created from markup.
- **Explicit waits only.** `WebDriverWait` with `expected_conditions`; the implicit wait is 0. The pages count their own redraws (`data-renders`) so a test waits for a redraw instead of sleeping. The only `time.sleep` calls are an optional demo pause (`--slow-mo`) and a 0.1 s poll while the test server starts.
- **Data-driven tests.** 92 test cases come from files in `data/`: five CSV files and one Excel workbook (`pricing_cases.xlsx`). The expected prices in the workbook were worked out by hand, not copied from the shop.
- **Login and session handling.** Only the login, register and security tests (and one hybrid test) use the login and register forms. Every other test creates a user through the API and sets the session cookie in the browser, which is faster and keeps one broken login from failing the whole suite.
- **Real browser features.** `confirm()` dialogs (accept and dismiss), a link that opens a new tab, a select box, double-click on Place order (that test would also pass without the page's own guard, because the server refuses a second order from an empty cart: bug 17 below), redirects with `?next=`, cookie flags and the browser console.
- **Isolation.** A new Chrome per test; each test makes its own user, and tests that change stock make their own product.
- **Failures leave evidence.** A failed test saves a screenshot, the page source and the browser console in `reports/failures/`.
- **The tests were tested.** `tools/inject_bugs.py` breaks the shop on purpose in 46 ways and checks the suite fails (results below).

## Project layout

```
app/                  QA Shop under test (app/static = pages, main.py = API, db.py = SQLite)
pages/                Page Objects
framework/            driver factory, API client, read-only DB client, data loader, builders, server starter
tests/ui/             browser tests
tests/hybrid/         UI + API + database scenarios
tests/api/            API tests
data/                 CSV and Excel test data
tools/                inject_bugs.py (proves the tests can fail), make_pricing_xlsx.py
docs/                 test plan, manual test cases, bug report template
.github/workflows/    CI
```

## Run it

Python 3.11 or newer and Google Chrome installed.

```bash
git clone https://github.com/SaudKagadi/qa-selenium-framework.git
cd qa-selenium-framework
python -m venv .venv
source .venv/bin/activate          # Windows: see below
pip install -r requirements.txt
pytest
```

The suite starts its own copy of the shop on a free port with a fresh database, and stops it afterwards. Selenium Manager (inside Selenium) finds or downloads the chromedriver that matches your Chrome, so the first run needs internet.

On Windows (Command Prompt) you do not need to activate the environment:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest
```

Useful variations (on Windows put `.venv\Scripts\python.exe -m` in front of `pytest`):

```bash
pytest -m smoke                       # quick check of the main paths
pytest tests/hybrid                   # the three-layer scenarios
pytest -n 4                           # parallel, 4 browsers at once
pytest --headed --slow-mo 0.5         # watch Chrome work, 0.5 s pause after each click
pytest --html=reports/report.html --self-contained-html
python tools/inject_bugs.py --check   # only verify the bug list (seconds)
python tools/inject_bugs.py           # run all 46 bugs (about an hour)
```

Settings (environment variables, all optional): `HEADLESS` (`0` to show Chrome), `CHROMEDRIVER_PATH`, `CHROME_BINARY`, `WAIT_SECONDS` (default 10), `SLOW_MO_SECONDS`. On Windows Command Prompt: `set HEADLESS=0`.

To explore the shop yourself: `python -m uvicorn app.main:app`, open http://127.0.0.1:8000/. Log in as a new user, or as `admin` / `Admin#1234` (the admin only matters for the API). `docs/MANUAL_TEST_CASES.md` has 31 manual cases to try first.

## Do the tests catch bugs?

`python tools/inject_bugs.py` copies the project, breaks one thing (in a page's JavaScript or in the API), runs the suite and records whether a test failed and which one.

46 bugs are injected: 20 in the pages (JavaScript, plus one HTML title) and 26 in the API. Result on this repository:

```
46 bugs injected, 43 expected to be caught, 3 expected to survive, 0 unexpected result(s).
```

Examples of what is caught: shipping threshold one paisa off, SAVE10 rounding up, FLAT500 minimum one paisa off, lockout after 4 tries, `//evil.example` accepted as the next page, product names inserted as HTML, session cookie readable by scripts, logout not ending the server session, any user reading anyone's order, stock not reduced after an order, Arabic-Indic digits accepted in a password or card number.

The three survivors are explained, not hidden:

- **Double-submit guard removed from checkout:** the button is disabled by the first submit, so a second click sends nothing. The bug cannot be observed.
- **Discount no longer capped at the subtotal:** SAVE10 is 10% and FLAT500 needs Rs. 2000, so no code can exceed the subtotal.
- **Page title changed:** no test checks the browser tab title. A gap I chose to leave; it would be a one-line test.

The first run found four real gaps in my tests: shipping shown as Rs. 0.00 instead of "Free", the discount shown without its minus sign, the code box not clearing after a code is applied, and a rejected order that could not be corrected and sent again (my helper turned "Free" into 0 and so hid the first two). I added a test for each and re-ran those bugs: all four were then caught. A review then found that Arabic-Indic digits passed the digit rules; I fixed the app, added tests and added two more bugs.

Two limits: a bug counts as "caught" when the suite exits with any failure, so a syntax error would also count; and the "first failure" line the tool prints is only the first one pytest lists when several tests fail in parallel. The bugs were run in four batches while I added tests, and the final suite (212 tests) was not re-run against all 46 bugs in one go; the 5 bugs touched by the last changes were re-run.


## Known limits

- **Chrome only.** Selenium can drive other browsers, but this suite was only run with Chrome. Firefox and Edge were not run.
- **Slow by design.** A new browser per test costs about 2 seconds a test; the whole suite takes about 1.5 minutes with `-n 4` and about 3.5 minutes without it, on a 2-core machine.
- **No visual, accessibility, performance or mobile testing.** Layout and keyboard use are manual cases only.
- **The shop is a test target.** It was not built for production (for example, sessions live in memory).
- Not tested: what the pages show when the server is unreachable.
