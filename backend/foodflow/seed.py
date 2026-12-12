"""Seed the demo catalogue and demo users.

Demo-only credentials (documented in .env.example / SETUP.md, never real
secrets): every demo user uses the password ``demo1234``.
Idempotent: running twice does not duplicate restaurants or users.
"""
import json
import os

from . import db, events, security
from .services import customers

DEMO_PASSWORD = "demo1234"

DEMO_USERS = [
    ("Demo Customer", "customer@foodflow.demo", "customer", "9876543210"),
    ("Demo Restaurant Owner", "owner@foodflow.demo", "owner", "9876543211"),
    ("Demo Delivery Partner", "partner@foodflow.demo", "partner", "9876543212"),
    ("Demo Admin", "admin@foodflow.demo", "admin", "9876543213"),
]


def seed() -> dict:
    db.init_all()
    users = {}
    for name, email, role, phone in DEMO_USERS:
        conn = db.connect("customers")
        try:
            row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if row is None:
                users[email] = customers.register(name, email, DEMO_PASSWORD, role, phone)["id"]
            else:
                users[email] = row["id"]
        finally:
            conn.close()
    owner_id = users["owner@foodflow.demo"]
    seed_path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "seed.json")
    with open(seed_path, encoding="utf-8") as fh:
        catalogue = json.load(fh)
    conn = db.connect("restaurants")
    try:
        existing = conn.execute("SELECT COUNT(*) AS n FROM restaurants").fetchone()["n"]
        if existing:
            return {"users": len(users), "restaurants": existing, "skipped": True}
        for restaurant in catalogue["restaurants"]:
            cur = conn.execute(
                """INSERT INTO restaurants (owner_id, name, cuisine, area, rating,
                   delivery_time_min, cost_for_two, offer, image, active)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (owner_id, restaurant["name"], restaurant["cuisine"], restaurant["area"],
                 restaurant["rating"], restaurant["delivery_time_min"],
                 restaurant["cost_for_two"], restaurant["offer"], restaurant["image"]),
            )
            restaurant_id = cur.lastrowid
            for item in restaurant["items"]:
                conn.execute(
                    """INSERT INTO menu_items (restaurant_id, name, description, price,
                       veg, available, image, options) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (restaurant_id, item["name"], item["description"], item["price"],
                     1 if item["veg"] else 0, 1 if item.get("available", True) else 0,
                     item["image"], json.dumps(item.get("options", []))),
                )
        conn.commit()
        count = conn.execute("SELECT COUNT(*) AS n FROM restaurants").fetchone()["n"]
        items = conn.execute("SELECT COUNT(*) AS n FROM menu_items").fetchone()["n"]
        return {"users": len(users), "restaurants": count, "menu_items": items, "skipped": False}
    finally:
        conn.close()


if __name__ == "__main__":
    print(seed())
