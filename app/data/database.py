"""SQLite connection, schema and first-run data."""
import sqlite3
import threading
from contextlib import contextmanager

from app import config
from app.data import seed

SCHEMA = """
CREATE TABLE IF NOT EXISTS admins (
    id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL COLLATE NOCASE,
    password_hash TEXT NOT NULL, created_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT UNIQUE NOT NULL,
    email TEXT NOT NULL DEFAULT '', password_hash TEXT NOT NULL, created_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS cafe_tables (
    id INTEGER PRIMARY KEY, label TEXT UNIQUE NOT NULL, seats INTEGER NOT NULL CHECK (seats > 0),
    zone TEXT NOT NULL, x REAL NOT NULL, y REAL NOT NULL);

CREATE TABLE IF NOT EXISTS menu_items (
    id INTEGER PRIMARY KEY, category TEXT NOT NULL CHECK (category IN ('coffee','brownie','waffle')),
    name TEXT UNIQUE NOT NULL, description TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
    price INTEGER NOT NULL CHECK (price > 0), image TEXT NOT NULL, available INTEGER NOT NULL DEFAULT 1);

CREATE TABLE IF NOT EXISTS pairings (
    id INTEGER PRIMARY KEY, first_id INTEGER NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    second_id INTEGER NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE, reason TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS favourites (
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    item_id INTEGER NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    PRIMARY KEY (customer_id, item_id));

CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, customer_id INTEGER REFERENCES customers(id),
    name TEXT NOT NULL, phone TEXT NOT NULL, email TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
    party INTEGER NOT NULL CHECK (party > 0), date TEXT NOT NULL, slot TEXT NOT NULL,
    table_id INTEGER NOT NULL REFERENCES cafe_tables(id),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','confirmed','seated','completed','cancelled')),
    created_at TEXT NOT NULL);

-- The database itself refuses to hold two live bookings for one table and slot.
CREATE UNIQUE INDEX IF NOT EXISTS one_live_booking_per_slot
    ON reservations (table_id, date, slot) WHERE status IN ('pending','confirmed','seated');

CREATE TABLE IF NOT EXISTS visits (
    id INTEGER PRIMARY KEY, reservation_id INTEGER REFERENCES reservations(id),
    table_id INTEGER REFERENCES cafe_tables(id), name TEXT NOT NULL DEFAULT 'Walk-in',
    party INTEGER NOT NULL CHECK (party > 0), checked_in TEXT NOT NULL, checked_out TEXT);

CREATE TABLE IF NOT EXISTS waitlist (
    id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), name TEXT NOT NULL,
    phone TEXT NOT NULL, party INTEGER NOT NULL, date TEXT NOT NULL, slot TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting','promoted','left')),
    reservation_id INTEGER REFERENCES reservations(id), created_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    text TEXT NOT NULL, is_sample INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL, percent INTEGER NOT NULL
    CHECK (percent BETWEEN 1 AND 90), start TEXT NOT NULL, end TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);

CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Database:
    def __init__(self, path=None):
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(str(path or config.DB_PATH), check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        with self.transaction():
            seed.fill_empty_tables(self)

    @contextmanager
    def transaction(self):
        """All statements inside either succeed together or are rolled back together."""
        with self.lock:
            if self.conn.in_transaction:      # already inside an outer transaction
                yield
                return
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
            self.conn.execute("COMMIT")

    def all(self, sql, *args):
        with self.lock:
            return [dict(row) for row in self.conn.execute(sql, args)]

    def one(self, sql, *args):
        with self.lock:
            row = self.conn.execute(sql, args).fetchone()
        return dict(row) if row else None

    def value(self, sql, *args):
        with self.lock:
            row = self.conn.execute(sql, args).fetchone()
        return row[0] if row else None

    def run(self, sql, *args):
        with self.lock:
            return self.conn.execute(sql, args).lastrowid

    def get_setting(self, key, default=None):
        value = self.value("SELECT value FROM settings WHERE key=?", key)
        return default if value is None else value

    def set_setting(self, key, value):
        self.run("INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", key, str(value))

    def close(self):
        self.conn.close()
