"""Live-broker integration test. Requires a REAL Kafka broker on
localhost:9094 (see VERIFICATION.md). Run explicitly:

    KAFKA_BOOTSTRAP_SERVERS=localhost:9094 python -m pytest tests/integration -v -m kafka

Never run by default CI: it needs the broker slot.
"""
import json
import os
import time
import uuid

import pytest

pytestmark = pytest.mark.kafka

BOOTSTRAP = "localhost:9094"

EXPECTED_SEQUENCE = [
    "order-created",
    "payment-completed",
    "restaurant-order-received",
    "restaurant-order-accepted",
    "food-preparing",
    "food-ready",
    "delivery-assigned",
    "order-picked-up",
    "order-delivered",
]

TOPICS = [
    "customer-registered", "order-created", "payment-initiated", "payment-completed",
    "payment-failed", "restaurant-order-received", "restaurant-order-accepted",
    "restaurant-order-rejected", "food-preparing", "food-ready", "delivery-assigned",
    "delivery-location-updated", "order-picked-up", "order-delivered", "order-cancelled",
    "notification-events", "order-retry", "order-dead-letter", "order-stats",
]


def _create_topics():
    from kafka.admin import KafkaAdminClient, NewTopic
    from kafka.errors import TopicAlreadyExistsError

    admin = KafkaAdminClient(bootstrap_servers=BOOTSTRAP, client_id="foodflow-test-admin")
    try:
        futures = admin.create_topics([NewTopic(t, 3, 1) for t in TOPICS])
        for _, future in futures.items():
            try:
                future.result(timeout=10)
            except TopicAlreadyExistsError:
                pass
    finally:
        admin.close()


def _wait_for(fn, timeout=30, interval=0.5, what="condition"):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = fn()
        if last:
            return last
        time.sleep(interval)
    raise AssertionError(f"timed out waiting for {what}; last={last!r}")


def test_live_broker_order_flow(tmp_path, monkeypatch):
    _create_topics()
    monkeypatch.setenv("FOODFLOW_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("KAFKA_ENABLED", "1")
    monkeypatch.setenv("RUN_CONSUMERS", "1")
    monkeypatch.setenv("KAFKA_BOOTSTRAP_SERVERS", BOOTSTRAP)

    from fastapi.testclient import TestClient

    from foodflow.app import app
    from foodflow.seed import seed

    assert seed()["restaurants"] == 8

    with TestClient(app) as client:
        def login(email):
            resp = client.post("/api/auth/login",
                               json={"email": email, "password": "demo1234"})
            assert resp.status_code == 200, resp.text
            return {"Authorization": f"Bearer {resp.json()['token']}"}

        customer = login("customer@foodflow.demo")
        owner = login("owner@foodflow.demo")
        partner = login("partner@foodflow.demo")

        restaurant = client.get("/api/restaurants").json()[0]
        item = [m for m in client.get(f"/api/restaurants/{restaurant['id']}/menu").json()
                if m["available"]][0]
        resp = client.post("/api/orders", json={
            "restaurant_id": restaurant["id"],
            "items": [{"menu_item_id": item["id"], "qty": 1}],
            "payment_method": "UPI"}, headers=customer)
        assert resp.status_code == 200, resp.text
        order_id = resp.json()["id"]

        # Payment + orders consumers drive PLACED -> PAYMENT_CONFIRMED.
        _wait_for(
            lambda: client.get(f"/api/orders/{order_id}", headers=customer).json()["status"]
            == "PAYMENT_CONFIRMED",
            what="PAYMENT_CONFIRMED")

        assert client.post(f"/api/restaurant/orders/{order_id}/accept",
                           headers=owner).json()["status"] == "ACCEPTED"
        assert client.post(f"/api/restaurant/orders/{order_id}/status",
                           json={"status": "PREPARING"}, headers=owner).json()["status"] == "PREPARING"
        assert client.post(f"/api/restaurant/orders/{order_id}/status",
                           json={"status": "READY"}, headers=owner).json()["status"] == "READY"

        assert client.post("/api/delivery/availability", json={"available": True},
                           headers=partner).status_code == 200
        _wait_for(
            lambda: client.get(f"/api/orders/{order_id}", headers=customer).json()["status"]
            == "ASSIGNED",
            what="ASSIGNED")

        assert client.post(f"/api/delivery/orders/{order_id}/pickup",
                           headers=partner).json()["status"] == "PICKED_UP"
        assert client.post(f"/api/delivery/orders/{order_id}/deliver",
                           headers=partner).json()["status"] == "DELIVERED"

        # Verify the event sequence on the broker with a fresh consumer group.
        from kafka import KafkaConsumer

        group = f"verify-{uuid.uuid4().hex[:8]}"
        consumer = KafkaConsumer(
            bootstrap_servers=BOOTSTRAP, group_id=group,
            auto_offset_reset="earliest", enable_auto_commit=False,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
            consumer_timeout_ms=20000,
        )
        consumer.subscribe([t for t in TOPICS if t != "order-stats"])
        seen: list[str] = []
        try:
            for record in consumer:
                event = record.value
                if event.get("order_id") == order_id and event["event_type"] not in seen:
                    seen.append(event["event_type"])
                if all(t in seen for t in EXPECTED_SEQUENCE):
                    break
        finally:
            consumer.close()
        missing = [t for t in EXPECTED_SEQUENCE if t not in seen]
        assert not missing, f"missing events on broker: {missing}; seen={seen}"
        # Event order on the broker must follow the lifecycle order.
        positions = [seen.index(t) for t in EXPECTED_SEQUENCE]
        assert positions == sorted(positions), f"events out of order: {seen}"
