import pytest

from foodflow import db, events
from foodflow.services import orders


def _make_order(data_dir, status="PLACED"):
    conn = db.connect("orders")
    try:
        cur = conn.execute(
            """INSERT INTO orders (customer_id, restaurant_id, status, subtotal, discount,
               gst, delivery_fee, total, created_at, updated_at)
               VALUES (1, 1, ?, 400, 0, 20, 30, 450, ?, ?)""",
            (status, events.now_iso(), events.now_iso()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def test_legal_transition(data_dir):
    order_id = _make_order(data_dir)
    updated = orders.transition(order_id, "PAYMENT_CONFIRMED")
    assert updated["status"] == "PAYMENT_CONFIRMED"


def test_illegal_transition_rejected(data_dir):
    order_id = _make_order(data_dir)
    with pytest.raises(ValueError, match="illegal transition"):
        orders.transition(order_id, "DELIVERED")


def test_terminal_state_has_no_transitions(data_dir):
    order_id = _make_order(data_dir, status="DELIVERED")
    with pytest.raises(ValueError, match="illegal transition"):
        orders.transition(order_id, "CANCELLED")


def test_full_lifecycle_transitions(data_dir):
    order_id = _make_order(data_dir)
    for status in ("PAYMENT_CONFIRMED", "ACCEPTED", "PREPARING", "READY", "ASSIGNED",
                   "PICKED_UP", "DELIVERED"):
        updated = orders.transition(order_id, status)
        assert updated["status"] == status


def test_coupon_fresh50_caps_at_100():
    totals = orders.compute_totals([{"price": 400, "qty": 1}], coupon="FRESH50")
    assert totals == {"subtotal": 400, "discount": 100, "gst": 15,
                      "delivery_fee": 30, "total": 345}


def test_coupon_free_delivery_above_499():
    totals = orders.compute_totals([{"price": 550, "qty": 1}])
    assert totals["delivery_fee"] == 0
    assert totals["gst"] == 28  # half-up rounding of 27.5
    assert totals["total"] == 578


def test_coupon_welcome100_minimum_order():
    with pytest.raises(ValueError, match="minimum order"):
        orders.compute_totals([{"price": 100, "qty": 1}], coupon="WELCOME100")
    totals = orders.compute_totals([{"price": 300, "qty": 1}], coupon="WELCOME100")
    assert totals["discount"] == 100


def test_unknown_coupon_rejected():
    with pytest.raises(ValueError, match="unknown coupon"):
        orders.compute_totals([{"price": 300, "qty": 1}], coupon="NOPE")
