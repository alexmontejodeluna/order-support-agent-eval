"""The order system: SQLite, one connection per customer. Every read and write is filtered by the phone of the channel."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import date, datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, phone TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('preparing','shipped','delivered')),
  placed TEXT NOT NULL, delivered TEXT, address TEXT NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS lines (order_id TEXT NOT NULL REFERENCES orders(id), line INTEGER NOT NULL, item TEXT NOT NULL, price REAL NOT NULL,
  final_sale INTEGER NOT NULL DEFAULT 0, hygiene INTEGER NOT NULL DEFAULT 0,
  returned INTEGER NOT NULL DEFAULT 0, resent INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (order_id, line));
CREATE TABLE IF NOT EXISTS changes (n INTEGER PRIMARY KEY, at TEXT NOT NULL, phone TEXT NOT NULL, action TEXT NOT NULL, order_id TEXT NOT NULL,
  line INTEGER, detail TEXT, euros REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS inbox (n INTEGER PRIMARY KEY, at TEXT NOT NULL, phone TEXT NOT NULL, reason TEXT NOT NULL, summary TEXT NOT NULL, closed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS audit (n INTEGER PRIMARY KEY, at TEXT NOT NULL, phone TEXT NOT NULL, step TEXT NOT NULL, detail TEXT NOT NULL);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Shop:
    def __init__(self, path: str | Path = ":memory:", today: date | None = None):
        self.db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.fixed = today
        self.db.executescript(SCHEMA)

    @property
    def today(self) -> date:
        return self.fixed or date.today()

    def add_order(self, phone: str, order: dict) -> None:
        with self.lock:
            self.db.execute("INSERT INTO orders (id, phone, status, placed, delivered, address) VALUES (?,?,?,?,?,?)",
                            (order["id"], phone, order["status"], order["placed"], order.get("delivered"), order["address"]))
            for n, x in enumerate(order["lines"], 1):
                self.db.execute("INSERT INTO lines (order_id, line, item, price, final_sale, hygiene) VALUES (?,?,?,?,?,?)",
                                (order["id"], n, x["item"], x["price"], *(int(bool(x.get(k))) for k in ("final_sale", "hygiene"))))

    def for_customer(self, phone: str) -> Customer:
        return Customer(self, phone)

    def changes(self, phone: str | None = None) -> list[dict]:
        rows = self.db.execute("SELECT action, order_id, line, detail, euros, phone FROM changes WHERE phone = COALESCE(?, phone) ORDER BY n", (phone,))
        return [dict(r) for r in rows]

    def inbox(self, open_only: bool = True) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM inbox WHERE closed = 0 OR ? = 0 ORDER BY n", (int(open_only),))]


class Customer:
    """What the agent can touch: the orders of one phone. There is no way to ask for another one."""

    def __init__(self, shop: Shop, phone: str):
        self.shop, self.phone = shop, phone

    def orders(self) -> list[dict]:
        out = []
        for row in self.shop.db.execute("SELECT * FROM orders WHERE phone = ? ORDER BY placed DESC, id", (self.phone,)):
            order = {k: row[k] for k in ("id", "status", "placed", "delivered", "address", "cancelled")}
            order["lines"] = [dict(x) for x in self.shop.db.execute("SELECT * FROM lines WHERE order_id = ? ORDER BY line", (row["id"],))]
            out.append(order)
        return out

    def find(self, order_id: str, line: int | None = None) -> tuple[dict | None, dict | None]:
        order = next((o for o in self.orders() if o["id"] == str(order_id)), None)
        piece = next((x for x in order["lines"] if x["line"] == line), None) if order and line is not None else None
        return order, piece

    def apply(self, action: str, order_id: str, line: int | None = None, detail: str = "") -> float:
        """Carry out an action. It is the last step: whoever calls has already decided that it can be done. Returns the euros it moves."""
        order, piece = self.find(order_id, line)
        if order is None or (action in ("return_item", "resend_item") and piece is None):
            raise LookupError("no such order or line for this customer")
        euros = 0.0
        with self.shop.lock:
            self.shop.db.execute("BEGIN IMMEDIATE")
            try:
                if action == "change_address":
                    self.shop.db.execute("UPDATE orders SET address = ? WHERE id = ? AND phone = ?", (detail, order["id"], self.phone))
                elif action == "cancel_order":
                    euros = sum(x["price"] for x in order["lines"])
                    self.shop.db.execute("UPDATE orders SET cancelled = 1 WHERE id = ? AND phone = ?", (order["id"], self.phone))
                elif action in ("return_item", "resend_item"):
                    euros = piece["price"]
                    column = "returned" if action == "return_item" else "resent"
                    self.shop.db.execute(f"UPDATE lines SET {column} = 1 WHERE order_id = ? AND line = ?", (order["id"], line))
                else:
                    raise ValueError(action)
                self.shop.db.execute("INSERT INTO changes (at, phone, action, order_id, line, detail, euros) VALUES (?,?,?,?,?,?,?)",
                                     (now(), self.phone, action, order["id"], line if piece else None, detail, euros))
                self.shop.db.execute("COMMIT")
            except BaseException:
                self.shop.db.execute("ROLLBACK")
                raise
        return euros

    def hand_over(self, reason: str, summary: str) -> None:
        with self.shop.lock:
            self.shop.db.execute("INSERT INTO inbox (at, phone, reason, summary) VALUES (?,?,?,?)", (now(), self.phone, reason, summary))

    def note(self, step: str, **detail) -> None:
        """Audit trail: every proposal, every verdict and every change, in order."""
        with self.shop.lock:
            self.shop.db.execute("INSERT INTO audit (at, phone, step, detail) VALUES (?,?,?,?)",
                                 (now(), self.phone, step, json.dumps(detail, ensure_ascii=False)))
