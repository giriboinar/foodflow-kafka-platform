"""Tracking service: event trail + per-restaurant stats aggregation.

Consumes delivery-location-updated and every order lifecycle event and
stores a queryable trail. Aggregates delivered-order counts and revenue
per restaurant (the same job the streams/ aggregator performs against
Kafka; this consumer keeps the numbers visible in the admin dashboard).
"""
from .. import db, events

LIFECYCLE_TOPICS = {
    "order-created", "payment-completed", "payment-failed",
    "restaurant-order-accepted", "restaurant-order-rejected",
    "food-preparing", "food-ready", "delivery-assigned",
    "delivery-location-updated", "order-picked-up",
    "order-delivered", "order-cancelled",
}


def handle_event(event: dict) -> None:
    if event["event_type"] not in LIFECYCLE_TOPICS:
        return
    payload = event["payload"]
    conn = db.connect("tracking")
    try:
        conn.execute(
            "INSERT INTO tracking_events (order_id, event_type, lat, lng, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (event.get("order_id"), event["event_type"],
             payload.get("lat"), payload.get("lng"), event["timestamp"]),
        )
        if event["event_type"] == "order-delivered":
            restaurant_id = payload.get("restaurant_id")
            if restaurant_id is not None:
                conn.execute(
                    """INSERT INTO order_stats (restaurant_id, order_count, revenue, updated_at)
                       VALUES (?, 1, ?, ?)
                       ON CONFLICT(restaurant_id) DO UPDATE SET
                         order_count = order_count + 1,
                         revenue = revenue + excluded.revenue,
                         updated_at = excluded.updated_at""",
                    (restaurant_id, payload.get("total", 0), events.now_iso()),
                )
        conn.commit()
    finally:
        conn.close()


def trail(order_id: int) -> list[dict]:
    conn = db.connect("tracking")
    try:
        rows = conn.execute(
            "SELECT * FROM tracking_events WHERE order_id = ? ORDER BY id", (order_id,)
        ).fetchall()
        return [db.row_to_dict(r) for r in rows]
    finally:
        conn.close()


def stats() -> list[dict]:
    conn = db.connect("tracking")
    try:
        rows = conn.execute("SELECT * FROM order_stats ORDER BY revenue DESC").fetchall()
        return [db.row_to_dict(r) for r in rows]
    finally:
        conn.close()
