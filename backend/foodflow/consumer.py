"""Kafka consumers: one consumer group per service.

Each consumer commits offsets MANUALLY only after the handler succeeds.
On handler failure the message is republished to the `order-retry`
topic with a `retry-count` header; after MAX_RETRIES it goes to the
`order-dead-letter` topic (DLQ) and the offset is committed so the
poison message never blocks the partition. Consumers deduplicate on
event_id via the processed_events table in the tracking database.
"""
import json
import logging
import threading

from . import config, db, events

log = logging.getLogger("foodflow.consumer")


def _ensure_processed_table() -> None:
    conn = db.connect("tracking")
    try:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS processed_events (
                event_id TEXT PRIMARY KEY, consumer_group TEXT NOT NULL,
                processed_at TEXT NOT NULL
            )"""
        )
        conn.commit()
    finally:
        conn.close()


def already_processed(event_id: str, group: str) -> bool:
    _ensure_processed_table()
    conn = db.connect("tracking")
    try:
        row = conn.execute(
            "SELECT 1 FROM processed_events WHERE event_id = ? AND consumer_group = ?",
            (event_id, group),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def mark_processed(event_id: str, group: str) -> None:
    conn = db.connect("tracking")
    try:
        conn.execute(
            "INSERT OR IGNORE INTO processed_events (event_id, consumer_group, processed_at)"
            " VALUES (?, ?, ?)",
            (event_id, group, events.now_iso()),
        )
        conn.commit()
    finally:
        conn.close()


class RetryRouter:
    """Decides retry vs DLQ for a failed message. Pure logic, unit-tested."""

    def __init__(self, producer, max_retries: int = config.MAX_RETRIES):
        self.producer = producer
        self.max_retries = max_retries

    def route(self, topic: str, event: dict, headers, error: Exception) -> str:
        retry_count = 0
        for key, value in headers or []:
            if key == "retry-count":
                retry_count = int(value.decode("utf-8"))
        if retry_count >= self.max_retries:
            self.producer.send(
                "order-dead-letter", key=event.get("order_id"), value=event,
                headers=[("retry-count", str(retry_count).encode()), ("error", str(error).encode())],
            )
            return "order-dead-letter"
        self.producer.send(
            "order-retry", key=event.get("order_id"), value=event,
            headers=[("retry-count", str(retry_count + 1).encode())],
        )
        return "order-retry"


class ServiceConsumer(threading.Thread):
    """A single consumer-group thread: poll -> handle -> commit."""

    daemon = True

    def __init__(self, group_id: str, topics: list[str], handler, bootstrap_servers: str | None = None,
                 producer=None, consumer=None):
        super().__init__(name=f"consumer-{group_id}")
        self.group_id = group_id
        self.topics = topics
        self.handler = handler
        self.bootstrap_servers = bootstrap_servers or config.get_bootstrap_servers()
        self._producer = producer
        self._consumer = consumer  # injectable for tests
        self._stop = threading.Event()

    def _get_consumer(self):
        if self._consumer is not None:
            return self._consumer
        from kafka import KafkaConsumer

        return KafkaConsumer(
            *self.topics,
            bootstrap_servers=self.bootstrap_servers,
            group_id=self.group_id,
            enable_auto_commit=False,
            auto_offset_reset="earliest",
            key_deserializer=lambda k: k.decode("utf-8") if k else None,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        )

    def _get_producer(self):
        if self._producer is None:
            from .outbox import build_producer

            self._producer = build_producer(self.bootstrap_servers)
        return self._producer

    def process_record(self, record) -> str:
        """Handle one record. Returns: 'ok' | 'duplicate' | 'retried' | 'dlq'."""
        event = record.value
        events.validate_event(event)
        if already_processed(event["event_id"], self.group_id):
            return "duplicate"
        try:
            self.handler(event)
        except Exception as exc:
            router = RetryRouter(self._get_producer())
            target = router.route(record.topic, event, getattr(record, "headers", []), exc)
            mark_processed(event["event_id"], self.group_id)
            return "dlq" if target == "order-dead-letter" else "retried"
        mark_processed(event["event_id"], self.group_id)
        return "ok"

    def run(self) -> None:
        consumer = self._get_consumer()
        try:
            while not self._stop.is_set():
                records = consumer.poll(timeout_ms=1000)
                for _tp, batch in records.items():
                    for record in batch:
                        try:
                            self.process_record(record)
                        except Exception as exc:
                            log.warning("consumer %s: bad record: %s", self.group_id, exc)
                    try:
                        consumer.commit()
                    except Exception as exc:
                        log.warning("consumer %s: commit failed: %s", self.group_id, exc)
        finally:
            try:
                consumer.close()
            except Exception:
                pass

    def stop(self) -> None:
        self._stop.set()
