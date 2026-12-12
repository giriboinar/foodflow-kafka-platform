"""SQLite storage. One database file per service under the data dir.

In production each service would own its database server; here each
service owns one SQLite file so service boundaries stay visible and the
outbox pattern (business row + outbox row in ONE transaction) is real.
"""
import os
import sqlite3

from . import config

SCHEMAS = {
    "customers": [
        """CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL, salt TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer',
            phone TEXT DEFAULT '', created_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS addresses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, label TEXT NOT NULL,
            line1 TEXT NOT NULL, area TEXT NOT NULL, city TEXT NOT NULL,
            pincode TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )""",
        """CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )""",
    ],
    "orders": [
        """CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL, restaurant_id INTEGER NOT NULL,
            status TEXT NOT NULL, subtotal INTEGER NOT NULL,
            discount INTEGER NOT NULL DEFAULT 0, gst INTEGER NOT NULL,
            delivery_fee INTEGER NOT NULL, total INTEGER NOT NULL,
            coupon TEXT DEFAULT '', address_id INTEGER,
            address_text TEXT DEFAULT '', payment_method TEXT DEFAULT 'UPI',
            idempotency_key TEXT UNIQUE, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL,
            menu_item_id INTEGER NOT NULL, name TEXT NOT NULL,
            price INTEGER NOT NULL, qty INTEGER NOT NULL,
            options TEXT DEFAULT '',
            FOREIGN KEY(order_id) REFERENCES orders(id)
        )""",
        """CREATE TABLE IF NOT EXISTS outbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL, payload TEXT NOT NULL,
            published INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )""",
    ],
    "payments": [
        """CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL UNIQUE, customer_id INTEGER NOT NULL,
            amount INTEGER NOT NULL, method TEXT NOT NULL,
            status TEXT NOT NULL, provider_ref TEXT DEFAULT '',
            idempotency_key TEXT UNIQUE, created_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS outbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL, payload TEXT NOT NULL,
            published INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )""",
    ],
    "restaurants": [
        """CREATE TABLE IF NOT EXISTS restaurants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER, name TEXT NOT NULL, cuisine TEXT NOT NULL,
            area TEXT NOT NULL, rating REAL NOT NULL DEFAULT 4.0,
            delivery_time_min INTEGER NOT NULL DEFAULT 30,
            cost_for_two INTEGER NOT NULL DEFAULT 400,
            offer TEXT DEFAULT '', image TEXT DEFAULT '', active INTEGER NOT NULL DEFAULT 1
        )""",
        """CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            restaurant_id INTEGER NOT NULL, name TEXT NOT NULL,
            description TEXT DEFAULT '', price INTEGER NOT NULL,
            veg INTEGER NOT NULL DEFAULT 1, available INTEGER NOT NULL DEFAULT 1,
            image TEXT DEFAULT '', options TEXT DEFAULT '[]',
            FOREIGN KEY(restaurant_id) REFERENCES restaurants(id)
        )""",
        """CREATE TABLE IF NOT EXISTS outbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL, payload TEXT NOT NULL,
            published INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )""",
    ],
    "delivery": [
        """CREATE TABLE IF NOT EXISTS deliveries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL UNIQUE, partner_id INTEGER,
            status TEXT NOT NULL DEFAULT 'PENDING',
            pickup_lat REAL, pickup_lng REAL,
            drop_lat REAL, drop_lng REAL, created_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS partner_status (
            partner_id INTEGER PRIMARY KEY, available INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS location_trail (
            id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL,
            lat REAL NOT NULL, lng REAL NOT NULL, created_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS outbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL, payload TEXT NOT NULL,
            published INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )""",
    ],
    "notifications": [
        """CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, order_id INTEGER,
            title TEXT NOT NULL, body TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
        )""",
    ],
    "tracking": [
        """CREATE TABLE IF NOT EXISTS tracking_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL, event_type TEXT NOT NULL,
            lat REAL, lng REAL, created_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS order_stats (
            restaurant_id INTEGER PRIMARY KEY,
            order_count INTEGER NOT NULL DEFAULT 0,
            revenue INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        )""",
    ],
}


def connect(service: str) -> sqlite3.Connection:
    """Open (and create) the database file for one service."""
    data_dir = os.path.abspath(config.get_data_dir())
    os.makedirs(data_dir, exist_ok=True)
    conn = sqlite3.connect(os.path.join(data_dir, f"{service}.db"))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(service: str) -> None:
    conn = connect(service)
    try:
        for stmt in SCHEMAS[service]:
            conn.execute(stmt)
        conn.commit()
    finally:
        conn.close()


def init_all() -> None:
    for service in config.SERVICE_NAMES:
        init_db(service)


def row_to_dict(row: sqlite3.Row) -> dict:
    return dict(row) if row is not None else None
