"""Payment service: mock provider + consumer of order-created.

The provider is a MOCK: no real money moves. It simulates success or
failure deterministically (payload flag `payment_simulate`) so the
payment-failed path is testable. Payments are idempotent on order_id:
a duplicate order-created event never charges twice.
"""
import uuid

from .. import db, events
from ..outbox import write_outbox


def process_payment(order_id: int, customer_id: int, amount: int, method: str,
                    simulate: str = "success") -> dict:
    conn = db.connect("payments")
    try:
        existing = conn.execute("SELECT * FROM payments WHERE order_id = ?", (order_id,)).fetchone()
        if existing:
            return db.row_to_dict(existing)
        status = "COMPLETED" if simulate != "fail" else "FAILED"
        cur = conn.execute(
            """INSERT INTO payments (order_id, customer_id, amount, method, status,
               provider_ref, idempotency_key, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (order_id, customer_id, amount, method, status,
             f"mock_{uuid.uuid4().hex[:12]}", f"pay-{order_id}", events.now_iso()),
        )
        payment = db.row_to_dict(
            conn.execute("SELECT * FROM payments WHERE id = ?", (cur.lastrowid,)).fetchone()
        )
        topic = "payment-completed" if status == "COMPLETED" else "payment-failed"
        event = events.build_event(
            topic,
            {"order_id": order_id, "customer_id": customer_id, "amount": amount,
             "method": method, "provider_ref": payment["provider_ref"], "mock": True},
            order_id=order_id,
        )
        write_outbox(conn, topic, event)
        initiated = events.build_event(
            "payment-initiated",
            {"order_id": order_id, "customer_id": customer_id, "amount": amount, "method": method},
            order_id=order_id,
        )
        write_outbox(conn, "payment-initiated", initiated)
        conn.commit()
        return payment
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def handle_order_created(event: dict) -> None:
    payload = event["payload"]
    process_payment(
        order_id=event["order_id"],
        customer_id=payload["customer_id"],
        amount=payload["total"],
        method=payload.get("payment_method", "UPI"),
        simulate=payload.get("payment_simulate", "success"),
    )
