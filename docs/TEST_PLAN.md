# Test plan: QA Shop (Selenium UI, API and database)

## 1. What is being tested

A small online shop written for this project so every layer can be inspected:

* **Web pages** (`app/static/`): log in, register, shop (search and sort), cart (quantities, discount codes), checkout, order confirmation and order history.
* **API** (`app/main.py`): FastAPI, JSON over HTTP, session cookie.
* **Database**: SQLite. Money is stored as whole cents.

The shop is a test target. It is not a product and nothing here claims production readiness.

## 2. Business rules the tests check

| Area | Rule |
|---|---|
| Username | 3-20 letters, digits or underscores; stored in lower case; "Sam" and "sam" are the same account |
| Password | 8-64 characters, at least one letter and one digit (0-9 only; Arabic-Indic digits do not count); stored as a PBKDF2 hash, never as text |
| Login | Unknown user and wrong password give the same message. A locked account says it is locked, so it does reveal that the name exists (kept as is, and tested). The 3rd wrong password locks the account (HTTP 423) and it stays locked, even for the right password. A correct login resets the counter |
| Protected pages | `/shop`, `/cart`, `/checkout`, `/orders`, `/confirmation` redirect a visitor to `/login?next=<page>`. After login the person goes to that page, but only if it is a path on this site |
| Session | Cookie is HttpOnly and SameSite=Lax. Logging out ends the session on the server too |
| Search | Case-insensitive, trimmed, at most 50 characters; `%` and `_` are ordinary characters |
| Stock label | "Out of stock" at 0, "Only N left" from 1 to 5, otherwise "In stock" |
| Cart | 1-10 of one product; quantity 0 in the cart removes the line; cannot add more than the stock; out-of-stock products cannot be added |
| Shipping | Rs. 49.00, free when subtotal minus discount is Rs. 1000.00 or more |
| SAVE10 | 10% off, rounded down to a whole paisa |
| FLAT500 | Rs. 500 off when the subtotal is at least Rs. 2000.00; if the cart later drops below that, the code stays but shows a warning and gives no discount |
| EXPIRED20 | With something in the cart: "Code has expired". Any other unknown code is "Invalid code". With an empty cart every code gives "Cart is empty" first. Codes are not case-sensitive |
| Checkout | Name 2-60 characters, address 5-120, postcode 6 digits not starting with 0, card 16 digits (spaces ignored); the terms box must be ticked (enforced by the page only: the API does not know about it, so no API test covers it); a card ending 0000 is declined and nothing changes |
| After an order | Stock goes down, cart and code are cleared, order total = subtotal - discount + shipping |
| Orders | A person can only see their own orders (others get 404) |

## 3. Scope

In scope: everything in section 2, as seen from the browser, the API and the database.

Out of scope (not tested here):

* Browsers other than Chrome (Selenium can drive others, but this suite was only run with Chrome)
* Performance, load, accessibility audits, visual layout, mobile screen sizes
* Security testing beyond access control, open-redirect, cookie flags and markup-injection checks
* Network failure messages (what the page shows when the server cannot be reached)
* Admin screens: there are none; the admin account is used only through the API to create test products

## 4. Approach

| Layer | How | Where |
|---|---|---|
| UI | Selenium drives Chrome through Page Objects | `tests/ui/`, `pages/` |
| UI + API + DB | Act in the browser, then compare the API response and the database rows | `tests/hybrid/` |
| API | Direct HTTP calls with `requests`, no browser | `tests/api/` |

Design rules:

* Page Objects hold the locators. Locators use ids, `data-testid` and visible link text, never styling classes. A few tests use the driver directly for browser features (tabs, cookie, double-click) and two use a CSS selector to prove no image was built from markup.
* Explicit waits only (`WebDriverWait`). The implicit wait is set to 0 so the two never add up. No fixed sleeps in tests; the only `time.sleep` calls are an optional demo pause (`--slow-mo`) and a 0.1 s poll while the test server starts.
* The shop pages count their own redraws (`data-renders`), so a test waits for "the list was redrawn" instead of guessing a time.
* Every test creates its own user through the API and logs in by setting the session cookie, so only the login tests use the login form. Tests that change stock create their own product.
* A new Chrome starts for every test, so no test can inherit another test's cookies or open page.
* Data-driven tests: CSV files (login, register, search, checkout, redirect targets) and an Excel file (pricing). Cells may hold placeholders such as `{unique:20}` or `{a:300}`; the loader fills them in.
* The expected prices in `data/pricing_cases.xlsx` were worked out by hand (`tools/make_pricing_xlsx.py`), not copied from the shop.
* The database is opened read-only by the tests.
* On failure a screenshot, the page source and the browser console are saved in `reports/failures/`.

## 5. Test data

* 14 seeded products (including two with stock 0 and 1, and two items priced Rs. 100 and Rs. 250 so exact Rs. 1000 and Rs. 2000 subtotals can be built).
* `admin` exists only for creating products; never use it for failed-login tests, because it would be locked.

## 6. Entry and exit

* Entry: `pip install -r requirements.txt`, Chrome installed.
* Exit: all tests pass on a clean checkout; `tools/inject_bugs.py` reports no unexpected result.

## 7. Known risks and limits

* Each test starts its own browser, so the suite takes about 2 seconds per UI test. Parallel runs (`-n 4`) cut the time but need memory.
* Chrome and chromedriver versions must match. Selenium Manager handles that when the machine has internet access.
* Timing-dependent UI behaviour (for example the double-click guard) is checked only where it can be observed reliably.
