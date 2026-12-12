"""Restaurant service: discovery, menus, order decisions."""
from .. import db, events
from . import orders as order_service
from ..outbox import write_outbox


def list_restaurants(search: str = "", cuisine: str = "", veg_only: bool = False,
                     sort: str = "rating") -> list[dict]:
    conn = db.connect("restaurants")
    try:
        rows = conn.execute("SELECT * FROM restaurants WHERE active = 1 ORDER BY id").fetchall()
        result = [db.row_to_dict(r) for r in rows]
    finally:
        conn.close()
    if search:
        needle = search.lower()
        result = [r for r in result if needle in r["name"].lower() or needle in r["cuisine"].lower()]
    if cuisine:
        result = [r for r in result if cuisine.lower() in r["cuisine"].lower()]
    if veg_only:
        result = [r for r in result if _restaurant_is_veg(r["id"])]
    if sort == "delivery_time":
        result.sort(key=lambda r: r["delivery_time_min"])
    elif sort == "cost":
        result.sort(key=lambda r: r["cost_for_two"])
    else:
        result.sort(key=lambda r: r["rating"], reverse=True)
    return result


def _restaurant_is_veg(restaurant_id: int) -> bool:
    conn = db.connect("restaurants")
    try:
        rows = conn.execute(
            "SELECT veg FROM menu_items WHERE restaurant_id = ?", (restaurant_id,)
        ).fetchall()
        return bool(rows) and all(r["veg"] for r in rows)
    finally:
        conn.close()


def get_restaurant(restaurant_id: int) -> dict | None:
    conn = db.connect("restaurants")
    try:
        row = conn.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
        return db.row_to_dict(row)
    finally:
        conn.close()


def get_menu(restaurant_id: int) -> list[dict]:
    conn = db.connect("restaurants")
    try:
        rows = conn.execute(
            "SELECT * FROM menu_items WHERE restaurant_id = ? ORDER BY id", (restaurant_id,)
        ).fetchall()
        items = []
        for r in rows:
            item = db.row_to_dict(r)
            import json as _json
            try:
                item["options"] = _json.loads(item["options"] or "[]")
            except ValueError:
                item["options"] = []
            items.append(item)
        return items
    finally:
        conn.close()


def search_menu(query: str) -> list[dict]:
    conn = db.connect("restaurants")
    try:
        rows = conn.execute(
            "SELECT * FROM menu_items WHERE name LIKE ? OR description LIKE ? ORDER BY id",
            (f"%{query}%", f"%{query}%"),
        ).fetchall()
        return [db.row_to_dict(r) for r in rows]
    finally:
        conn.close()


def update_menu_item(item_id: int, price: int | None = None, available: bool | None = None) -> dict:
    conn = db.connect("restaurants")
    try:
        row = conn.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise ValueError("menu item not found")
        if price is not None:
            conn.execute("UPDATE menu_items SET price = ? WHERE id = ?", (price, item_id))
        if available is not None:
            conn.execute("UPDATE menu_items SET available = ? WHERE id = ?", (1 if available else 0, item_id))
        conn.commit()
        return db.row_to_dict(conn.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone())
    finally:
        conn.close()


def restaurant_orders(owner_id: int | None = None) -> list[dict]:
    """Orders for restaurants owned by owner_id (None = all, admin use)."""
    restaurant_ids = None
    if owner_id is not None:
        conn = db.connect("restaurants")
        try:
            rows = conn.execute(
                "SELECT id FROM restaurants WHERE owner_id = ?", (owner_id,)
            ).fetchall()
            restaurant_ids = [r["id"] for r in rows]
        finally:
            conn.close()
    all_orders = order_service.list_orders()
    if restaurant_ids is None:
        return all_orders
    return [o for o in all_orders if o["restaurant_id"] in restaurant_ids]


def _emit(conn, topic: str, order: dict) -> None:
    order_service.publish_order_event(conn, topic, order)


def accept_order(order_id: int) -> dict:
    conn = db.connect("orders")
    try:
        updated = order_service.transition(order_id, "ACCEPTED", conn=conn)
        _emit(conn, "restaurant-order-accepted", updated)
        conn.commit()
        return order_service.get_order(order_id)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def reject_order(order_id: int, reason: str = "restaurant rejected") -> dict:
    conn = db.connect("orders")
    try:
        updated = order_service.transition(order_id, "REJECTED", conn=conn)
        _emit(conn, "restaurant-order-rejected", updated)
        conn.commit()
        return order_service.get_order(order_id)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def set_status(order_id: int, status: str) -> dict:
    if status not in ("PREPARING", "READY"):
        raise ValueError("restaurant may only set PREPARING or READY")
    conn = db.connect("orders")
    try:
        updated = order_service.transition(order_id, status, conn=conn)
        _emit(conn, "food-preparing" if status == "PREPARING" else "food-ready", updated)
        conn.commit()
        return order_service.get_order(order_id)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def stats(owner_id: int | None = None) -> dict:
    orders = restaurant_orders(owner_id)
    completed = [o for o in orders if o["status"] == "DELIVERED"]
    return {
        "total_orders": len(orders),
        "delivered": len(completed),
        "revenue": sum(o["total"] for o in completed),
        "pending": len([o for o in orders if o["status"] in ("PLACED", "PAYMENT_CONFIRMED", "ACCEPTED")]),
    }
