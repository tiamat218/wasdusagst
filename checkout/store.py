"""SQLite order store for the checkout service."""
from __future__ import annotations

import json
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from contextlib import contextmanager
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class OrderStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _db(self):
        connection = self._connect()
        try:
            yield connection
        finally:
            connection.close()

    def init(self) -> None:
        with self._db() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    provider_id TEXT,
                    email TEXT NOT NULL,
                    amount_cents INTEGER NOT NULL,
                    currency TEXT NOT NULL,
                    status TEXT NOT NULL,
                    download_token TEXT UNIQUE,
                    consents TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    paid_at TEXT,
                    raw TEXT
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_orders_provider ON orders(provider, provider_id)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_orders_token ON orders(download_token)"
            )
            connection.commit()

    @staticmethod
    def _public(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["consents"] = json.loads(data.get("consents") or "{}")
        return data

    def create_order(
        self,
        provider: str,
        email: str,
        amount_cents: int,
        currency: str,
        consents: dict[str, bool],
    ) -> dict[str, Any]:
        order_id = "ORD-" + secrets.token_urlsafe(12)
        with self._db() as connection:
            connection.execute(
                """
                INSERT INTO orders
                (id, provider, email, amount_cents, currency, status, consents, created_at)
                VALUES (?, ?, ?, ?, ?, 'created', ?, ?)
                """,
                (
                    order_id,
                    provider,
                    email,
                    amount_cents,
                    currency,
                    json.dumps(consents, ensure_ascii=False),
                    _now(),
                ),
            )
            connection.commit()
            row = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return self._public(row)

    def set_provider_id(self, order_id: str, provider_id: str) -> None:
        with self._db() as connection:
            connection.execute(
                "UPDATE orders SET provider_id = ? WHERE id = ?",
                (provider_id, order_id),
            )
            connection.commit()

    def get(self, order_id: str) -> dict[str, Any] | None:
        with self._db() as connection:
            row = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return self._public(row) if row else None

    def get_by_provider_id(self, provider: str, provider_id: str) -> dict[str, Any] | None:
        with self._db() as connection:
            row = connection.execute(
                "SELECT * FROM orders WHERE provider = ? AND provider_id = ?",
                (provider, provider_id),
            ).fetchone()
        return self._public(row) if row else None

    def get_by_token(self, token: str) -> dict[str, Any] | None:
        with self._db() as connection:
            row = connection.execute(
                "SELECT * FROM orders WHERE download_token = ?",
                (token,),
            ).fetchone()
        return self._public(row) if row else None

    def mark_paid(self, order_id: str, provider_id: str | None = None, raw: str | None = None) -> dict[str, Any]:
        with self._db() as connection:
            row = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            if not row:
                raise KeyError(order_id)
            token = row["download_token"] or secrets.token_urlsafe(32)
            connection.execute(
                """
                UPDATE orders
                SET status = 'paid',
                    paid_at = COALESCE(paid_at, ?),
                    download_token = ?,
                    provider_id = COALESCE(?, provider_id),
                    raw = COALESCE(?, raw)
                WHERE id = ?
                """,
                (_now(), token, provider_id, raw, order_id),
            )
            connection.commit()
            updated = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return self._public(updated)

    def mark_failed(self, order_id: str, raw: str | None = None) -> None:
        with self._db() as connection:
            connection.execute(
                "UPDATE orders SET status = 'failed', raw = COALESCE(?, raw) WHERE id = ? AND status != 'paid'",
                (raw, order_id),
            )
            connection.commit()
