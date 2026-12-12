"""Outbox relay + retry/DLQ routing with a fake producer (no broker needed)."""
import json

import pytest

from foodflow import db, events
from foodflow.consumer import RetryRouter
from foodflow.outbox import OutboxRelay


class FakeFuture:
    def get(self, timeout=None):
        return None


class FakeProducer:
    def __init__(self, fail=False):
        self.sent = []
        self.fail = fail

    def send(self, topic, key=None, value=None, headers=None):
        if self.fail:
            raise RuntimeError("kafka down")
        self.sent.append({"topic": topic, "key": key, "value": value, "headers": headers})
        return FakeFuture()

    def flush(self, timeout=None):
        return None

    def close(self, timeout=None):
        return None


def _pending_row(data_dir):
    conn = db.connect("orders")
    try:
        event = events.build_event("order-created", {"order_id": 1}, order_id=1)
        conn.execute(
            "INSERT INTO outbox (topic, payload, published, created_at) VALUES (?, ?, 0, ?)",
            ("order-created", json.dumps(event), event["timestamp"]),
        )
        conn.commit()
        return event
    finally:
        conn.close()


def test_relay_publishes_and_marks_published(data_dir, monkeypatch):
    monkeypatch.setenv("KAFKA_ENABLED", "1")
    event = _pending_row(data_dir)
    producer = FakeProducer()
    relay = OutboxRelay(producer=producer)
    assert relay.relay_once() == 1
    assert producer.sent[0]["topic"] == "order-created"
    assert producer.sent[0]["value"]["event_id"] == event["event_id"]
    conn = db.connect("orders")
    try:
        row = conn.execute("SELECT published FROM outbox").fetchone()
        assert row["published"] == 1
    finally:
        conn.close()


def test_relay_keeps_rows_when_kafka_down(data_dir, monkeypatch):
    monkeypatch.setenv("KAFKA_ENABLED", "1")
    _pending_row(data_dir)
    relay = OutboxRelay(producer=FakeProducer(fail=True))
    assert relay.relay_once() == 0
    conn = db.connect("orders")
    try:
        row = conn.execute("SELECT published FROM outbox").fetchone()
        assert row["published"] == 0
    finally:
        conn.close()


def test_retry_router_first_failure_goes_to_retry():
    producer = FakeProducer()
    router = RetryRouter(producer, max_retries=3)
    event = events.build_event("order-created", {"order_id": 5}, order_id=5)
    target = router.route("order-created", event, [], RuntimeError("boom"))
    assert target == "order-retry"
    assert producer.sent[0]["topic"] == "order-retry"
    assert producer.sent[0]["headers"] == [("retry-count", b"1")]


def test_retry_router_exhausted_goes_to_dlq():
    producer = FakeProducer()
    router = RetryRouter(producer, max_retries=3)
    event = events.build_event("order-created", {"order_id": 5}, order_id=5)
    target = router.route(
        "order-created", event, [("retry-count", b"3")], RuntimeError("boom"))
    assert target == "order-dead-letter"
    assert producer.sent[0]["topic"] == "order-dead-letter"


def test_schema_validation_locally():
    import importlib.util
    import json as _json
    import os

    root = os.path.join(os.path.dirname(__file__), "..", "..")
    spec = importlib.util.spec_from_file_location(
        "schema_registry_client", os.path.join(root, "schemas", "schema_registry_client.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    schema = _json.load(open(os.path.join(root, "schemas", "order-created-v1.json")))
    event = events.build_event(
        "order-created",
        {"order_id": 1, "customer_id": 1, "restaurant_id": 1, "total": 345,
         "items": [{"menu_item_id": 1, "name": "X", "price": 345, "qty": 1}]},
        order_id=1, schema_version=1)
    validate_locally = module.validate_locally
    validate_locally(schema, event)
    bad = dict(event)
    bad["payload"] = {"order_id": 1}
    with pytest.raises(Exception):
        validate_locally(schema, bad)
