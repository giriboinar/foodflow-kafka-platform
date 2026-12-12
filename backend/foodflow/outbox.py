"""Transactional outbox + relay.

The outbox pattern is what makes event publishing reliable: the business
row and the outbox row are written in the SAME database transaction, so
an event can never be lost between "order saved" and "event published".
A background relay thread reads unpublished outbox rows and publishes
them to Kafka with an idempotent producer (enable.idempotence=True,
acks=all). If Kafka is down, rows stay unpublished and are retried —
nothing is lost, delivery is at-least-once, and consumers deduplicate
on event_id.
"""
import json
import logging
import threading
import time

from . import config, db, events

log = logging.getLogger("foodflow.outbox")

OUTBOX_SERVICES = ("orders", "payments", "restaurants", "delivery")


def write_outbox(conn, topic: str, event: dict) -> None:
    """Insert an outbox row using the caller's open transaction."""
    conn.execute(
        "INSERT INTO outbox (topic, payload, published, created_at) VALUES (?, ?, 0, ?)",
        (topic, json.dumps(event), event["timestamp"]),
    )


def build_producer(bootstrap_servers: str):
    from kafka import KafkaProducer

    return KafkaProducer(
        bootstrap_servers=bootstrap_servers,
        key_serializer=lambda k: str(k).encode("utf-8") if k is not None else None,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        enable_idempotence=True,
        acks="all",
        retries=5,
        retry_backoff_ms=500,
        linger_ms=10,
    )


class OutboxRelay(threading.Thread):
    """Polls every outbox table and publishes unpublished rows."""

    daemon = True

    def __init__(self, bootstrap_servers: str | None = None, poll_interval: float = 1.0,
                 producer=None):
        super().__init__(name="outbox-relay")
        self.bootstrap_servers = bootstrap_servers or config.get_bootstrap_servers()
        self.poll_interval = poll_interval
        self._producer = producer  # injectable for tests
        self._stop = threading.Event()
        self.published_count = 0

    def _get_producer(self):
        if self._producer is None:
            self._producer = build_producer(self.bootstrap_servers)
        return self._producer

    def relay_once(self) -> int:
        """Publish all pending rows once. Returns rows published."""
        if not config.kafka_enabled():
            return 0
        try:
            producer = self._get_producer()
        except Exception as exc:  # Kafka down: keep rows, retry later
            log.warning("outbox relay: producer unavailable: %s", exc)
            return 0
        total = 0
        for service in OUTBOX_SERVICES:
            conn = db.connect(service)
            try:
                rows = conn.execute(
                    "SELECT id, topic, payload FROM outbox WHERE published = 0 ORDER BY id LIMIT 100"
                ).fetchall()
                for row in rows:
                    event = json.loads(row["payload"])
                    key = event.get("order_id") or event["event_id"]
                    future = producer.send(row["topic"], key=key, value=event)
                    future.get(timeout=10)
                    conn.execute("UPDATE outbox SET published = 1 WHERE id = ?", (row["id"],))
                    conn.commit()
                    total += 1
            except Exception as exc:
                log.warning("outbox relay: %s publish failed: %s", service, exc)
                conn.rollback()
            finally:
                conn.close()
        try:
            producer.flush(timeout=5)
        except Exception:
            pass
        self.published_count += total
        return total

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                self.relay_once()
            except Exception as exc:  # never kill the relay thread
                log.warning("outbox relay error: %s", exc)
            self._stop.wait(self.poll_interval)

    def stop(self) -> None:
        self._stop.set()
        if self._producer is not None:
            try:
                self._producer.close(timeout=5)
            except Exception:
                pass


def relay_once(producer=None, bootstrap_servers: str | None = None) -> int:
    """One-shot relay, used by tests and the verify script."""
    relay = OutboxRelay(bootstrap_servers=bootstrap_servers, producer=producer)
    return relay.relay_once()
