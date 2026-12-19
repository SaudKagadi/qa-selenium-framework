"""Read-only SQL access for verifying what the API actually stored.

The connection is opened read-only on purpose: a test can look at the database
but never change it, so a passing test cannot be the result of the test itself
writing the data it later checks.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


class DbClient:
    def __init__(self, path: Path) -> None:
        uri = Path(path).resolve().as_uri() + "?mode=ro"
        self._conn = sqlite3.connect(uri, uri=True, timeout=10)
        self._conn.row_factory = sqlite3.Row

    def close(self) -> None:
        self._conn.close()

    def all(self, sql: str, params: Sequence[Any] = ()) -> List[Dict[str, Any]]:
        # fetchall() always: an unfinished SELECT would keep a read lock open
        # and make the API's next write wait.
        rows = self._conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def one(self, sql: str, params: Sequence[Any] = ()) -> Optional[Dict[str, Any]]:
        rows = self.all(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql: str, params: Sequence[Any] = ()) -> Any:
        rows = self._conn.execute(sql, params).fetchall()
        return rows[0][0] if rows else None
