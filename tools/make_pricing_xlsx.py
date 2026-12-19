"""Create data/pricing_cases.xlsx.

Why a script and not a hand-made file? So the cases can be read, reviewed and
changed as text. Every expected amount below was worked out by hand from the
rules in docs/TEST_PLAN.md (the calculation is shown in the note column), NOT
copied from what the shop answered.

Prices (Rs.): Sticky Notes 49, Spiral Notebook 99, Gel Pen Pack 120, Python Crash Course 549,
Laptop Stand 999, Steel Ruler 100, Coffee Mug 250, Desk Lamp 1299, Wireless Mouse 499.
Rules: SAVE10 = 10% off. FLAT500 = Rs. 500 off when the subtotal is at least Rs. 2000.
Shipping = Rs. 49, free when (subtotal - discount) is Rs. 1000 or more.
"""
from pathlib import Path

from openpyxl import Workbook

ROWS = [
    # id, items, code, subtotal, discount, shipping, total, note
    ("one_cheap_item", "Sticky Notes x1", None, 49.00, 0.00, 49.00, 98.00, "49 + 49 shipping"),
    ("two_items", "Spiral Notebook x1; Gel Pen Pack x1", None, 219.00, 0.00, 49.00, 268.00, "99 + 120 = 219; + 49"),
    ("quantity_three", "Spiral Notebook x3", None, 297.00, 0.00, 49.00, 346.00, "99 x 3 = 297; + 49"),
    ("just_below_free_shipping", "Laptop Stand x1", None, 999.00, 0.00, 49.00, 1048.00, "999 is Re. 1 short of free shipping"),
    ("exactly_free_shipping", "Coffee Mug x4", None, 1000.00, 0.00, 0.00, 1000.00, "250 x 4 = 1000 exactly: shipping is free"),
    ("above_free_shipping", "Steel Ruler x10; Sticky Notes x1", None, 1049.00, 0.00, 0.00, 1049.00, "1000 + 49"),
    ("large_order", "Desk Lamp x2; Wireless Mouse x1", None, 3097.00, 0.00, 0.00, 3097.00, "2598 + 499"),
    ("save10_small_cart", "Python Crash Course x1", "SAVE10", 549.00, 54.90, 49.00, 543.10, "549 - 54.90 = 494.10; + 49"),
    ("save10_lowercase_code", "Python Crash Course x1", "save10", 549.00, 54.90, 49.00, 543.10, "the code is not case sensitive"),
    ("save10_shipping_stays_just_below", "Spiral Notebook x9; Gel Pen Pack x1; Steel Ruler x1", "SAVE10", 1111.00, 111.10, 49.00, 1048.90, "1111 - 111.10 = 999.90: below 1000, so shipping applies"),
    ("save10_shipping_becomes_free", "Sticky Notes x8; Gel Pen Pack x6", "SAVE10", 1112.00, 111.20, 0.00, 1000.80, "1112 - 111.20 = 1000.80: free shipping"),
    ("flat500_exact_minimum", "Coffee Mug x8", "FLAT500", 2000.00, 500.00, 0.00, 1500.00, "subtotal exactly 2000: code allowed"),
    ("flat500_above_minimum", "Sticky Notes x1; Coffee Mug x8", "FLAT500", 2049.00, 500.00, 0.00, 1549.00, "2049 - 500"),
    ("flat500_large", "Laptop Stand x5", "FLAT500", 4995.00, 500.00, 0.00, 4495.00, "999 x 5 = 4995; - 500"),
]

HEADER = ("id", "items", "code", "subtotal", "discount", "shipping", "total", "note")


def main() -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "pricing"
    sheet.append(HEADER)
    for row in ROWS:
        sheet.append(row)
    for column, width in zip("ABCDEFGH", (36, 52, 10, 10, 10, 10, 10, 60)):
        sheet.column_dimensions[column].width = width
    for cells in sheet.iter_rows(min_row=2, min_col=4, max_col=7):
        for cell in cells:
            cell.number_format = "0.00"
    target = Path(__file__).resolve().parents[1] / "data" / "pricing_cases.xlsx"
    workbook.save(target)
    print(f"wrote {target} ({len(ROWS)} cases)")


if __name__ == "__main__":
    main()
