"""Full order lifecycle through the REST API, driving the Kafka consumer
handlers directly (KAFKA_ENABLED=0 in this fixture, so no broker is
needed). Proves: register/login, discovery, order creation with coupon
math, payment + restaurant events, restaurant decisions, delivery
assignment/pickup/deliver, cancel rules, and illegal transitions -> 409.
"""
import json

from foodflow import db, events
from foodflow.services import delivery as delivery_service
from foodflow.services import orders as order_service
from foodflow.services import payments as payment_service


def login_as(client, email):
    resp = client.post(
        "/api/auth/login", json={"email": email, "password": "demo1234"})
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]


def _outbox_events(service, topic):
    conn = db.connect(service)
    try:
        rows = conn.execute(
            "SELECT payload FROM outbox WHERE topic = ? ORDER BY id", (topic,)
        ).fetchall()
        return [json.loads(r["payload"]) for r in rows]
    finally:
        conn.close()


def _first_restaurant_and_item(client):
    restaurants = client.get("/api/restaurants").json()
    assert len(restaurants) == 8
    restaurant = restaurants[0]
    menu = client.get(f"/api/restaurants/{restaurant['id']}/menu").json()
    available = [m for m in menu if m["available"]]
    assert available
    return restaurant, available[0]


def test_full_lifecycle_delivered(authed_client):
    client = authed_client
    restaurant, item = _first_restaurant_and_item(client)

    # Create order with a coupon.
    resp = client.post("/api/orders", json={
        "restaurant_id": restaurant["id"],
        "items": [{"menu_item_id": item["id"], "qty": 2}],
        "payment_method": "UPI", "coupon": "FRESH50"})
    assert resp.status_code == 200, resp.text
    order = resp.json()
    assert order["status"] == "PLACED"
    expected = order_service.compute_totals([{"price": item["price"], "qty": 2}], "FRESH50")
    assert order["total"] == expected["total"]

    # Payment consumer: order-created -> payment-completed.
    created = _outbox_events("orders", "order-created")
    assert len(created) == 1
    payment_service.handle_order_created(created[0])
    completed = _outbox_events("payments", "payment-completed")
    assert len(completed) == 1

    # Orders consumer: payment-completed -> PAYMENT_CONFIRMED + restaurant notified.
    order_service.handle_payment_completed(completed[0])
    assert order_service.get_order(order["id"])["status"] == "PAYMENT_CONFIRMED"
    assert _outbox_events("orders", "restaurant-order-received")

    # Restaurant portal: accept -> preparing -> ready.
    owner_token = login_as(client, "owner@foodflow.demo")
    headers = {"Authorization": f"Bearer {owner_token}"}
    assert client.post(f"/api/restaurant/orders/{order['id']}/accept",
                       headers=headers).json()["status"] == "ACCEPTED"
    assert client.post(f"/api/restaurant/orders/{order['id']}/status",
                       json={"status": "PREPARING"}, headers=headers).json()["status"] == "PREPARING"
    assert client.post(f"/api/restaurant/orders/{order['id']}/status",
                       json={"status": "READY"}, headers=headers).json()["status"] == "READY"

    # Delivery consumer: food-ready -> assignment (partner available).
    partner_token = login_as(client, "partner@foodflow.demo")
    partner_headers = {"Authorization": f"Bearer {partner_token}"}
    partner = client.get("/api/auth/me", headers=partner_headers).json()
    assert client.post("/api/delivery/availability", json={"available": True},
                       headers=partner_headers).status_code == 200
    ready = _outbox_events("orders", "food-ready")
    assert len(ready) == 1
    delivery_service.handle_food_ready(ready[0])
    assert order_service.get_order(order["id"])["status"] == "ASSIGNED"

    # Partner: pickup -> deliver. Location update recorded + event written.
    assert client.post(f"/api/delivery/orders/{order['id']}/pickup",
                       headers=partner_headers).json()["status"] == "PICKED_UP"
    loc = client.post("/api/delivery/location",
                      json={"order_id": order["id"], "lat": 12.9716, "lng": 77.5946},
                      headers=partner_headers)
    assert loc.status_code == 200
    assert client.post(f"/api/delivery/orders/{order['id']}/deliver",
                       headers=partner_headers).json()["status"] == "DELIVERED"

    # Tracking + history + earnings all reflect the delivery.
    tracking = client.get(f"/api/orders/{order['id']}/tracking").json()
    assert tracking["simulated"] is True
    assert tracking["route"]
    history = client.get("/api/delivery/history", headers=partner_headers).json()
    assert len(history) == 1
    earnings = client.get("/api/delivery/earnings", headers=partner_headers).json()
    assert earnings["deliveries"] == 1 and earnings["earnings"] == 40


def test_payment_failure_cancels_order(authed_client):
    client = authed_client
    restaurant, item = _first_restaurant_and_item(client)
    resp = client.post("/api/orders", json={
        "restaurant_id": restaurant["id"],
        "items": [{"menu_item_id": item["id"], "qty": 1}],
        "payment_method": "UPI", "payment_simulate": "fail"})
    order = resp.json()
    created = _outbox_events("orders", "order-created")[-1]
    payment_service.handle_order_created(created)
    failed = _outbox_events("payments", "payment-failed")
    assert len(failed) == 1
    order_service.handle_payment_failed(failed[0])
    assert order_service.get_order(order["id"])["status"] == "CANCELLED"


def test_cancel_rules_and_illegal_transition(authed_client):
    client = authed_client
    restaurant, item = _first_restaurant_and_item(client)
    order = client.post("/api/orders", json={
        "restaurant_id": restaurant["id"],
        "items": [{"menu_item_id": item["id"], "qty": 1}]}).json()
    # Cancel while PLACED works.
    assert client.post(f"/api/orders/{order['id']}/cancel").json()["status"] == "CANCELLED"
    # Illegal transition via restaurant API -> 409.
    owner_token = login_as(client, "owner@foodflow.demo")
    headers = {"Authorization": f"Bearer {owner_token}"}
    resp = client.post(f"/api/restaurant/orders/{order['id']}/accept", headers=headers)
    assert resp.status_code == 409
    # Cancel of a cancelled order -> 400.
    resp = client.post(f"/api/orders/{order['id']}/cancel")
    assert resp.status_code == 400


def test_reject_path(authed_client):
    client = authed_client
    restaurant, item = _first_restaurant_and_item(client)
    order = client.post("/api/orders", json={
        "restaurant_id": restaurant["id"],
        "items": [{"menu_item_id": item["id"], "qty": 1}]}).json()
    created = _outbox_events("orders", "order-created")[-1]
    payment_service.handle_order_created(created)
    completed = _outbox_events("payments", "payment-completed")[-1]
    order_service.handle_payment_completed(completed)
    owner_token = login_as(client, "owner@foodflow.demo")
    headers = {"Authorization": f"Bearer {owner_token}"}
    assert client.post(f"/api/restaurant/orders/{order['id']}/reject",
                       headers=headers).json()["status"] == "REJECTED"


def test_unavailable_item_and_bad_coupon_rejected(authed_client):
    client = authed_client
    restaurants = client.get("/api/restaurants").json()
    found_unavailable = False
    for restaurant in restaurants:
        for item in client.get(f"/api/restaurants/{restaurant['id']}/menu").json():
            if not item["available"]:
                resp = client.post("/api/orders", json={
                    "restaurant_id": restaurant["id"],
                    "items": [{"menu_item_id": item["id"], "qty": 1}]})
                assert resp.status_code == 400
                found_unavailable = True
    assert found_unavailable, "seed must contain an unavailable item"
    restaurant, item = _first_restaurant_and_item(client)
    resp = client.post("/api/orders", json={
        "restaurant_id": restaurant["id"],
        "items": [{"menu_item_id": item["id"], "qty": 1}], "coupon": "BOGUS"})
    assert resp.status_code == 400


def test_auth_and_admin_guards(client):
    # No token -> 401.
    assert client.get("/api/orders").status_code == 401
    # Customer cannot use admin endpoints -> 403.
    customer_token = login_as(client, "customer@foodflow.demo")
    headers = {"Authorization": f"Bearer {customer_token}"}
    assert client.get("/api/admin/overview", headers=headers).status_code == 403
    # Admin can.
    admin_token = login_as(client, "admin@foodflow.demo")
    overview = client.get("/api/admin/overview",
                          headers={"Authorization": f"Bearer {admin_token}"}).json()
    assert overview["restaurants"] == 8
    # Wrong password -> 401.
    assert client.post("/api/auth/login",
                       json={"email": "customer@foodflow.demo",
                             "password": "nope"}).status_code == 401


def test_idempotent_order_creation(authed_client):
    client = authed_client
    restaurant, item = _first_restaurant_and_item(client)
    body = {"restaurant_id": restaurant["id"],
            "items": [{"menu_item_id": item["id"], "qty": 1}]}
    first = client.post("/api/orders", json=body,
                        headers={"Idempotency-Key": "key-123"}).json()
    second = client.post("/api/orders", json=body,
                         headers={"Idempotency-Key": "key-123"}).json()
    assert first["id"] == second["id"]
