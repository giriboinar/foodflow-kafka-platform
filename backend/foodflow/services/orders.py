"""Order service: creation, state machine, cancellation, tracking reads."""
from .. import config, db, events
from ..outbox import write_outbox


def compute_totals(items: list[dict], coupon: str = "") -> dict:
    """items: [{price, qty}]. Returns subtotal/discount/gst/delivery_fee/total in rupees."""
    subtotal = sum(item["price"] * item["qty"] for item in items)
    discount = 0
    if coupon:
        rule = config.COUPONS.get(coupon.upper())
        if rule is None:
            raise ValueError(f"unknown coupon: {coupon}")
        kind, value, max_discount, min_order = rule
        if subtotal < min_order:
            raise ValueError(f"coupon {coupon} needs a minimum order of Rs {min_order}")
        discount = subtotal * value // 100 if kind == "percent" else value
        discount = min(discount, max_discount, subtotal)
    gst = ((subtotal - discount) * config.GST_PERCENT + 50) // 100  # half-up, matches frontend Math.round
    delivery_fee = 0 if (subtotal - discount) >= config.FREE_DELIVERY_ABOVE else config.DELIVERY_FEE
    total = subtotal - discount + gst + delivery_fee
    return {
        "subtotal": subtotal, "discount": discount, "gst": gst,
        "delivery_fee": delivery_fee, "total": total,
    }


def transition(order_id: int, new_status: str, conn=None) -> dict:
    """Apply a state-machine transition or raise ValueError (409 in the API)."""
    own = conn is None
    if own:
        conn = db.connect("orders")
    try:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if row is None:
            raise ValueError("order not found")
        allowed = config.ORDER_TRANSITIONS[row["status"]]
        if new_status not in allowed:
            raise ValueError(f"illegal transition {row['status']} -> {new_status}")
        conn.execute(
            "UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, events.now_iso(), order_id),
        )
        if own:
            conn.commit()
        updated = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return db.row_to_dict(updated)
    finally:
        if own:
            conn.close()


def publish_order_event(conn, topic: str, order: dict, extra: dict | None = None) -> None:
    payload = {"order_id": order["id"], "customer_id": order["customer_id"],
               "restaurant_id": order["restaurant_id"], "total": order["total"],
               "status": order["status"]}
    if extra:
        payload.update(extra)
    event = events.build_event(topic, payload, order_id=order["id"])
    write_outbox(conn, topic, event)


def create_order(customer_id: int, restaurant_id: int, items: list[dict],
                 address_id: int | None, coupon: str = "",
                 payment_method: str = "UPI", idempotency_key: str | None = None,
                 payment_simulate: str = "success") -> dict:
    if not items:
        raise ValueError("order needs at least one item")
    # Validate menu items + prices against the restaurant database.
    rconn = db.connect("restaurants")
    try:
        restaurant = rconn.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
        if restaurant is None:
            raise ValueError("restaurant not found")
        resolved = []
        for item in items:
            row = rconn.execute(
                "SELECT * FROM menu_items WHERE id = ? AND restaurant_id = ?",
                (item["menu_item_id"], restaurant_id),
            ).fetchone()
            if row is None:
                raise ValueError(f"menu item {item['menu_item_id']} not found")
            if not row["available"]:
                raise ValueError(f"menu item {row['name']} is unavailable")
            qty = int(item.get("qty", 1))
            if qty < 1:
                raise ValueError("qty must be >= 1")
            resolved.append({"menu_item_id": row["id"], "name": row["name"],
                             "price": row["price"], "qty": qty,
                             "options": str(item.get("options", ""))})
    finally:
        rconn.close()
    totals = compute_totals(resolved, coupon)
    address_text = ""
    if address_id:
        cconn = db.connect("customers")
        try:
            addr = cconn.execute(
                "SELECT * FROM addresses WHERE id = ? AND user_id = ?", (address_id, customer_id)
            ).fetchone()
            if addr:
                address_text = f"{addr['line1']}, {addr['area']}, {addr['city']} {addr['pincode']}"
        finally:
            cconn.close()
    conn = db.connect("orders")
    try:
        if idempotency_key:
            existing = conn.execute(
                "SELECT * FROM orders WHERE idempotency_key = ?", (idempotency_key,)
            ).fetchone()
            if existing:
                return get_order(existing["id"])
        cur = conn.execute(
            """INSERT INTO orders (customer_id, restaurant_id, status, subtotal, discount,
               gst, delivery_fee, total, coupon, address_id, address_text, payment_method,
               idempotency_key, created_at, updated_at)
               VALUES (?, ?, 'PLACED', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (customer_id, restaurant_id, totals["subtotal"], totals["discount"], totals["gst"],
             totals["delivery_fee"], totals["total"], coupon.upper(), address_id, address_text,
             payment_method, idempotency_key, events.now_iso(), events.now_iso()),
        )
        order_id = cur.lastrowid
        for item in resolved:
            conn.execute(
                "INSERT INTO order_items (order_id, menu_item_id, name, price, qty, options)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (order_id, item["menu_item_id"], item["name"], item["price"], item["qty"], item["options"]),
            )
        order = db.row_to_dict(conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
        publish_order_event(conn, "order-created", order,
                            {"items": resolved, "payment_simulate": payment_simulate})
        conn.commit()
        return order
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_order(order_id: int) -> dict | None:
    conn = db.connect("orders")
    try:
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if order is None:
            return None
        result = db.row_to_dict(order)
        items = conn.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
        result["items"] = [db.row_to_dict(i) for i in items]
        return result
    finally:
        conn.close()


def list_orders(customer_id: int | None = None) -> list[dict]:
    conn = db.connect("orders")
    try:
        if customer_id is None:
            rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM orders WHERE customer_id = ? ORDER BY id DESC", (customer_id,)
            ).fetchall()
        return [db.row_to_dict(r) for r in rows]
    finally:
        conn.close()


def cancel_order(order_id: int, customer_id: int) -> dict:
    conn = db.connect("orders")
    try:
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if order is None:
            raise ValueError("order not found")
        if order["customer_id"] != customer_id:
            raise ValueError("not your order")
        if order["status"] not in config.CANCELLABLE_STATUSES:
            raise ValueError(f"cannot cancel an order in status {order['status']}")
        updated = transition(order_id, "CANCELLED", conn=conn)
        publish_order_event(conn, "order-cancelled", updated, {"reason": "cancelled by customer"})
        conn.commit()
        return get_order(order_id)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def handle_payment_completed(event: dict) -> None:
    """PLACED -> PAYMENT_CONFIRMED, then tell the restaurant + the customer."""
    order_id = event["order_id"]
    conn = db.connect("orders")
    try:
        updated = transition(order_id, "PAYMENT_CONFIRMED", conn=conn)
        publish_order_event(conn, "restaurant-order-received", updated)
        notify = events.build_event(
            "notification-events",
            {"user_id": updated["customer_id"], "order_id": order_id,
             "title": "Payment confirmed",
             "body": f"Payment of Rs {updated['total']} confirmed for order #{order_id}."},
            order_id=order_id,
        )
        write_outbox(conn, "notification-events", notify)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def handle_payment_failed(event: dict) -> None:
    order_id = event["order_id"]
    conn = db.connect("orders")
    try:
        updated = transition(order_id, "CANCELLED", conn=conn)
        publish_order_event(conn, "order-cancelled", updated, {"reason": "payment failed"})
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
