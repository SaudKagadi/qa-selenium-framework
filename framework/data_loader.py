"""Read test data from CSV and Excel files in the data/ folder.

Data-driven testing: the test code is written once, and each row of a file is
one test case. To add a case, add a row; no Python is needed.

Placeholders inside a cell (resolved when the test runs):
    {x:300}      the character x repeated 300 times (for length boundaries)
    {user}       a name the test passes in (see resolve())
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping

import pytest

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
_REPEAT = re.compile(r"\{(.):(\d+)\}")
_NAME = re.compile(r"\{([A-Za-z_]+)\}")


def load_csv(filename: str) -> List[Dict[str, str]]:
    """Rows of a CSV file as dictionaries. Lines starting with # are comments."""
    path = DATA_DIR / filename
    with open(path, newline="", encoding="utf-8-sig") as handle:
        lines = [line for line in handle if line.strip() and not line.lstrip().startswith("#")]
    rows = list(csv.DictReader(lines))
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids)), f"{filename}: duplicate ids"
    return rows


def load_xlsx(filename: str, sheet: str) -> List[Dict[str, Any]]:
    """Rows of one sheet of an Excel file; the first row holds the column names."""
    from openpyxl import load_workbook

    workbook = load_workbook(DATA_DIR / filename, read_only=True, data_only=True)
    try:
        rows = list(workbook[sheet].iter_rows(values_only=True))
    finally:
        workbook.close()
    header = [str(name) for name in rows[0]]
    records = [dict(zip(header, row)) for row in rows[1:] if any(cell is not None for cell in row)]
    ids = [str(r["id"]) for r in records]
    assert len(ids) == len(set(ids)), f"{filename}/{sheet}: duplicate ids"
    return records


def cases(rows: List[Dict[str, Any]]):
    """Turn data rows into pytest parameters, named by the row's id column."""
    return [pytest.param(row, id=str(row["id"])) for row in rows]


def resolve(text: str, names: Mapping[str, str] | None = None) -> str:
    """Fill placeholders in one cell."""
    text = _REPEAT.sub(lambda m: m.group(1) * int(m.group(2)), text)
    if names:
        text = _NAME.sub(lambda m: names.get(m.group(1), m.group(0)), text)
    return text
