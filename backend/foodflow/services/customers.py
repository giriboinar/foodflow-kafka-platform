"""Customer service: registration, login, profile, addresses."""
from .. import db, events, security
from ..outbox import write_outbox


def register(name: str, email: str, password: str, role: str = "customer", phone: str = "") -> dict:
    if role not in ("customer", "owner", "partner", "admin"):
        raise ValueError("invalid role")
    password_hash, salt = security.hash_password(password)
    conn = db.connect("customers")
    try:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, salt, role, phone, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, email, password_hash, salt, role, phone, events.now_iso()),
        )
        user_id = cur.lastrowid
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    event = events.build_event(
        "customer-registered",
        {"user_id": user_id, "name": name, "email": email, "role": role},
    )
    conn = db.connect("orders")
    try:
        write_outbox(conn, "customer-registered", event)
        conn.commit()
    finally:
        conn.close()
    return {"id": user_id, "name": name, "email": email, "role": role, "phone": phone}


def authenticate(email: str, password: str) -> dict | None:
    conn = db.connect("customers")
    try:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    if not security.verify_password(password, row["password_hash"], row["salt"]):
        return None
    return db.row_to_dict(row)


def list_users() -> list[dict]:
    conn = db.connect("customers")
    try:
        rows = conn.execute("SELECT id, name, email, role, phone, created_at FROM users ORDER BY id").fetchall()
        return [db.row_to_dict(r) for r in rows]
    finally:
        conn.close()


def add_address(user_id: int, label: str, line1: str, area: str, city: str, pincode: str) -> dict:
    conn = db.connect("customers")
    try:
        cur = conn.execute(
            "INSERT INTO addresses (user_id, label, line1, area, city, pincode) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, label, line1, area, city, pincode),
        )
        address_id = cur.lastrowid
        conn.commit()
        row = conn.execute("SELECT * FROM addresses WHERE id = ?", (address_id,)).fetchone()
        return db.row_to_dict(row)
    finally:
        conn.close()


def list_addresses(user_id: int) -> list[dict]:
    conn = db.connect("customers")
    try:
        rows = conn.execute("SELECT * FROM addresses WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
        return [db.row_to_dict(r) for r in rows]
    finally:
        conn.close()


def handle_customer_registered(event: dict) -> None:
    """Welcome notification for a new customer."""
    payload = event["payload"]
    conn = db.connect("notifications")
    try:
        conn.execute(
            "INSERT INTO notifications (user_id, order_id, title, body, created_at) VALUES (?, NULL, ?, ?, ?)",
            (payload["user_id"], "Welcome to FoodFlow",
             "Good Food. Fast Delivery. Your account is ready — order something tasty."),
        )
        conn.commit()
    finally:
        conn.close()
