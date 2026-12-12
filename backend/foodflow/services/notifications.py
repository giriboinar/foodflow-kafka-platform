"""Notification service: stores in-app notifications from events."""
from .. import db


def handle_notification_event(event: dict) -> None:
    payload = event["payload"]
    conn = db.connect("notifications")
    try:
        conn.execute(
            "INSERT INTO notifications (user_id, order_id, title, body, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (payload.get("user_id"), event.get("order_id"),
             payload.get("title", event["event_type"]),
             payload.get("body", ""), event["timestamp"]),
        )
        conn.commit()
    finally:
        conn.close()


def list_notifications(user_id: int) -> list[dict]:
    conn = db.connect("notifications")
    try:
        rows = conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 50", (user_id,)
        ).fetchall()
        return [db.row_to_dict(r) for r in rows]
    finally:
        conn.close()
