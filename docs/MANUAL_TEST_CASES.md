# Manual test cases: QA Shop

Run these by hand before reading the automated tests. Start the app:

```
python -m uvicorn app.main:app
```

(Windows: `.venv\Scripts\python.exe -m uvicorn app.main:app`), then open http://127.0.0.1:8000/. To start from a clean database, stop the app and delete `data/shop.db`.

| ID | Area | Steps | Expected | Automated by |
|----|------|-------|----------|--------------|
| MC-01 | Register | Open /register, username `asha_01`, password `Passw0rd!` twice | You land on /shop, logged in as asha_01 | `test_register.py` (CSV rows `username_*_ok`) |
| MC-02 | Register | Register `ASHA_01` again | `Username is already taken` | `test_taken_username_is_refused_whatever_its_case` |
| MC-03 | Register | Different text in the two password boxes | `Passwords do not match`, no account created | `test_register.py` (CSV) |
| MC-04 | Register | Password `password` (no digit) | The password rule message | `test_register.py` (CSV) |
| MC-05 | Login | Wrong password once | `Invalid username or password` | `test_login.py` (CSV) |
| MC-06 | Login | Wrong password three times in a row | Third attempt: `Account locked after 3 failed attempts`; now even the right password is refused | `test_third_wrong_password_locks_the_account` |
| MC-07 | Login | Two wrong passwords, then the right one, then two wrong again | Not locked (the counter was reset by the good login) | `test_a_good_login_resets_the_failure_count` |
| MC-08 | Access | Logged out, open /cart | You are sent to /login?next=%2Fcart; after logging in you land on /cart | `test_protected_pages_send_visitors_to_the_login_page` |
| MC-09 | Access | Open `/login?next=//evil.example` and log in | You land on /shop, not on another site | `test_where_login_sends_the_person_next` |
| MC-10 | Shop | Search `python`, then `PYTHON`, then `  python  ` | Same result each time | `test_search_cases` (CSV) |
| MC-11 | Shop | Search `%` | "No products match" (it is not a wildcard) | `test_search_cases` (CSV) |
| MC-12 | Shop | Sort by price high to low | Prices go down the page | `test_shop.py` |
| MC-13 | Shop | Look at Limited Edition Planner and Last Copy Atlas | Planner: Out of stock, button disabled; Atlas: Only 1 left | `test_shop.py` |
| MC-14 | Cart | Add Steel Ruler (Rs. 100.00), open the cart, set its quantity to 3 and press Update | Badge shows 3; the line total is Rs. 300.00 | `test_changing_the_quantity_updates_line_total_summary_and_badge` |
| MC-15 | Cart | Set the quantity to 11, press Update | Error message and the box goes back to the real quantity | `test_invalid_quantities_are_refused_and_nothing_changes` |
| MC-16 | Cart | Press Remove, then Cancel in the browser's question box | The item stays | `test_choosing_cancel_in_the_confirm_box_keeps_the_item` |
| MC-17 | Cart | Press Remove, then OK | The item goes; "Removed ..." message | `test_remove_asks_for_confirmation_and_removes_after_yes` |
| MC-18 | Cart | Cart of exactly Rs. 1000.00 | Shipping shows Free | `test_cart.py` (Excel row) |
| MC-19 | Cart | Cart of Rs. 999.00 (UI) or 999.99 (API) | Shipping Rs. 49.00 | `test_pricing_cases_from_excel` (999.00 row), `test_free_shipping_starts_at_exactly_rs_1000` (API) |
| MC-20 | Codes | Apply `save10` | Accepted (case is ignored) | `test_pricing_cases_from_excel` (a lower-case code row) |
| MC-21 | Codes | Apply `FLAT500` to a cart under Rs. 2000 | `Code FLAT500 needs a subtotal of at least Rs. 2000.00` | `test_codes_that_are_refused` |
| MC-22 | Codes | Apply FLAT500 to Rs. 2000+, then lower the quantity below Rs. 2000 | Warning shown, no discount | `test_cart.py` |
| MC-23 | Codes | Apply `EXPIRED20`, then `BOGUS` | `Code has expired`, then `Invalid code` | `test_codes_that_are_refused` |
| MC-24 | Checkout | Submit with the terms box not ticked | `Please accept the terms and conditions` | `test_terms_must_be_accepted` |
| MC-25 | Checkout | Click the terms link | A new tab opens with the terms; the checkout tab keeps what you typed | `test_terms_link_opens_a_second_tab_and_leaves_the_form_alone` |
| MC-26 | Checkout | Postcode `012345`, then `12345`, then `400001` | First two rejected, last accepted | `test_checkout.py` (CSV) |
| MC-27 | Checkout | Card `4111 1111 1111 0000` | `Payment declined`; cart and stock unchanged | `test_checkout.py` (CSV), `test_declined_card_changes_nothing` |
| MC-28 | Checkout | Valid details | Confirmation page "Thank you for your order" with the right total; cart is empty afterwards | `test_checkout.py`, `test_orders.py` |
| MC-29 | Orders | Open /orders after an order | The order is listed; View opens it | `test_orders.py` |
| MC-30 | Session | Log out, press the browser's Back button | You cannot see the shop; you are sent to the login page | `test_logging_out_ends_the_session_everywhere` |
| MC-31 | Security | Create a product named `<b>bold</b>` through the API, add it to the cart | The cart shows the text literally, no bold | `test_product_names_with_markup_stay_text_in_the_cart` |

Not automated: narrow-screen layout, keyboard-only use (Tab order), screen readers, printing.
