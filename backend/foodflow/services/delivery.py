"""Delivery service: assignment, simulated GPS, history, earnings.

GPS coordinates are SIMULATED: routes are straight-line interpolations
between the restaurant and the customer address around central
Bengaluru. Nothing here is real-time device tracking.
"""
import math

from .. import db, events
from . import orders as order_service
from ..outbox import write_outbox

BENGALURU_CENTER = (12.9716, 77.5946)


def coords_for(seed: int) -> tuple[float, float]:
    """Deterministic simulated coordinates near the city centre."""
    lat = BENGALURU_CENTER[0] + ((seed * 37 % 100) - 50) / 1000.0
    lng = BENGALURU_CENTER[1] + ((seed * 53 % 100) - 50) / 1000.0
    return (round(lat, 5), round(lng, 5))


def interpolate_route(start: tuple[float, float], end: tuple[float, float], steps: int = 10):
    return [
        (round(start[0] + (end[0] - start[0]) * i / steps, 5),
         round(start[1] + (end[1] - start[1]) * i / steps, 5))
        for i in range(steps + 1)
    ]


def set_availability(partner_id: int, available: bool) -> None:
    conn = db.connect("delivery")
    try:
        conn.execute(
            "INSERT INTO partner_status (partner_id, available, updated_at) VALUES (?, ?, ?)"
            " ON CONFLICT(partner_id) DO UPDATE SET available = excluded.available,"
            " updated_at = excluded.updated_at",
            (partner_id, 1 if available else 0, events.now_iso()),
        )
        conn.commit()
    finally:
        conn.close()
    if available:
        assign_pending(partner_id)


def available_partners() -> list[int]:
    conn = db.connect("delivery")
    try:
        rows = conn.execute(
            "SELECT partner_id FROM partner_status WHERE available = 1 ORDER BY partner_id"
        ).fetchall()
        return [r["partner_id"] for r in rows]
    finally:
        conn.close()


def assign_pending(partner_id: int) -> list[dict]:
    """Assign unassigned READY deliveries to this partner."""
    assigned = []
    conn = db.connect("delivery")
    try:
        rows = conn.execute(
            "SELECT * FROM deliveries WHERE partner_id IS NULL AND status = 'PENDING' ORDER BY id"
        ).fetchall()
        for row in rows:
            conn.execute(
                "UPDATE deliveries SET partner_id = ?, status = 'ASSIGNED' WHERE id = ?",
                (partner_id, row["id"]),
            )
            assigned.append(db.row_to_dict(row))
        conn.commit()
    finally:
        conn.close()
    for delivery in assigned:
        _emit_assignment(delivery, partner_id)
    return assigned


def _emit_assignment(delivery: dict, partner_id: int) -> None:
    order = order_service.get_order(delivery["order_id"])
    if order is None:
        return
    conn = db.connect("orders")
    try:
        updated = order_service.transition(order["id"], "ASSIGNED", conn=conn)
        order_service.publish_order_event(
            conn, "delivery-assigned", updated, {"partner_id": partner_id})
        conn.commit()
    except Exception:
        conn.rollback()
    finally:
        conn.close()


def handle_food_ready(event: dict) -> None:
    """Create a delivery row and assign the first available partner."""
    order_id = event["order_id"]
    conn = db.connect("delivery")
    try:
        existing = conn.execute("SELECT * FROM deliveries WHERE order_id = ?", (order_id,)).fetchone()
        if existing:
            return
        pickup = coords_for(event["payload"]["restaurant_id"])
        drop = coords_for(order_id + 7)
        conn.execute(
            """INSERT INTO deliveries (order_id, partner_id, status, pickup_lat, pickup_lng,
               drop_lat, drop_lng, created_at) VALUES (?, NULL, 'PENDING', ?, ?, ?, ?, ?)""",
            (order_id, pickup[0], pickup[1], drop[0], drop[1], events.now_iso()),
        )
        conn.commit()
        delivery = db.row_to_dict(
            conn.execute("SELECT * FROM deliveries WHERE order_id = ?", (order_id,)).fetchone()
        )
    finally:
        conn.close()
    partners = available_partners()
    if partners:
        _emit_assignment(delivery, partners[0])
        conn = db.connect("delivery")
        try:
            conn.execute(
                "UPDATE deliveries SET partner_id = ?, status = 'ASSIGNED' WHERE id = ?",
                (partners[0], delivery["id"]),
            )
            conn.commit()
        finally:
            conn.close()


def _delivery_for_order(order_id: int) -> dict | None:
    conn = db.connect("delivery")
    try:
        row = conn.execute("SELECT * FROM deliveries WHERE order_id = ?", (order_id,)).fetchone()
        return db.row_to_dict(row)
    finally:
        conn.close()


def accept_delivery(order_id: int, partner_id: int) -> dict:
    delivery = _delivery_for_order(order_id)
    if delivery is None:
        raise ValueError("no delivery for this order")
    conn = db.connect("delivery")
    try:
        conn.execute(
            "UPDATE deliveries SET partner_id = ?, status = 'ACCEPTED' WHERE id = ?",
            (partner_id, delivery["id"]),
        )
        conn.commit()
    finally:
        conn.close()
    return _delivery_for_order(order_id)


def pickup_order(order_id: int, partner_id: int) -> dict:
    delivery = _delivery_for_order(order_id)
    if delivery is None:
        raise ValueError("no delivery for this order")
    conn = db.connect("orders")
    try:
        updated = order_service.transition(order_id, "PICKED_UP", conn=conn)
        order_service.publish_order_event(conn, "order-picked-up", updated, {"partner_id": partner_id})
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    conn = db.connect("delivery")
    try:
        conn.execute("UPDATE deliveries SET status = 'PICKED_UP' WHERE order_id = ?", (order_id,))
        conn.commit()
    finally:
        conn.close()
    return order_service.get_order(order_id)


def deliver_order(order_id: int, partner_id: int) -> dict:
    delivery = _delivery_for_order(order_id)
    if delivery is None:
        raise ValueError("no delivery for this order")
    conn = db.connect("orders")
    try:
        updated = order_service.transition(order_id, "DELIVERED", conn=conn)
        order_service.publish_order_event(conn, "order-delivered", updated, {"partner_id": partner_id})
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    conn = db.connect("delivery")
    try:
        conn.execute("UPDATE deliveries SET status = 'DELIVERED' WHERE order_id = ?", (order_id,))
        conn.commit()
    finally:
        conn.close()
    return order_service.get_order(order_id)


def record_location(order_id: int, lat: float, lng: float) -> dict:
    conn = db.connect("delivery")
    try:
        conn.execute(
            "INSERT INTO location_trail (order_id, lat, lng, created_at) VALUES (?, ?, ?, ?)",
            (order_id, lat, lng, events.now_iso()),
        )
        conn.commit()
    finally:
        conn.close()
    # Publish the location event through the delivery outbox.
    event = events.build_event(
        "delivery-location-updated",
        {"order_id": order_id, "lat": lat, "lng": lng, "simulated": True},
        order_id=order_id,
    )
    conn = db.connect("delivery")
    try:
        write_outbox(conn, "delivery-location-updated", event)
        conn.commit()
    finally:
        conn.close()
    return {"order_id": order_id, "lat": lat, "lng": lng}


def assigned_deliveries(partner_id: int) -> list[dict]:
    conn = db.connect("delivery")
    try:
        rows = conn.execute(
            "SELECT * FROM deliveries WHERE partner_id = ? ORDER BY id DESC", (partner_id,)
        ).fetchall()
        result = []
        for row in rows:
            item = db.row_to_dict(row)
            item["order"] = order_service.get_order(item["order_id"])
            result.append(item)
        return result
    finally:
        conn.close()


def history(partner_id: int) -> list[dict]:
    return [d for d in assigned_deliveries(partner_id) if d["status"] == "DELIVERED"]


def earnings(partner_id: int) -> dict:
    delivered = history(partner_id)
    return {
        "partner_id": partner_id,
        "deliveries": len(delivered),
        "earnings": len(delivered) * 40,  # Rs 40 simulated fee per delivery
        "currency": "INR",
    }
