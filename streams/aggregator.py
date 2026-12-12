"""Stream aggregation job (Python): per-restaurant order stats.

Reads order-delivered events, aggregates order count + revenue per
restaurant in a tumbling 60-second window, writes the aggregate to the
tracking database and publishes it to the `order-stats` topic. This is
the Python equivalent of the Java Kafka Streams topology in
streams/java/ — same input, same output, no JVM needed for local runs.

Run:  KAFKA_BOOTSTRAP_SERVERS=localhost:9094 python streams/aggregator.py
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from foodflow import db, events  # noqa: E402

WINDOW_SECONDS = 60


class Aggregator:
    def __init__(self):
        self.counts: dict[int, dict] = {}

    def apply(self, event: dict) -> dict | None:
        """Fold one order-delivered event. Returns a flushed aggregate or None."""
        if event["event_type"] != "order-delivered":
            return None
        payload = event["payload"]
        restaurant_id = payload["restaurant_id"]
        bucket = self.counts.setdefault(
            restaurant_id, {"order_count": 0, "revenue": 0, "window_start": time.time()})
        bucket["order_count"] += 1
        bucket["revenue"] += payload.get("total", 0)
        if time.time() - bucket["window_start"] >= WINDOW_SECONDS:
            return self.flush(restaurant_id)
        return None

    def flush(self, restaurant_id: int) -> dict:
        bucket = self.counts.pop(restaurant_id)
        aggregate = {
            "restaurant_id": restaurant_id,
            "order_count": bucket["order_count"],
            "revenue": bucket["revenue"],
            "window_seconds": WINDOW_SECONDS,
        }
        conn = db.connect("tracking")
        try:
            conn.execute(
                """INSERT INTO order_stats (restaurant_id, order_count, revenue, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(restaurant_id) DO UPDATE SET
                     order_count = order_count + excluded.order_count,
                     revenue = revenue + excluded.revenue,
                     updated_at = excluded.updated_at""",
                (restaurant_id, bucket["order_count"], bucket["revenue"], events.now_iso()),
            )
            conn.commit()
        finally:
            conn.close()
        return aggregate


def main() -> None:
    from kafka import KafkaConsumer, KafkaProducer

    bootstrap = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9094")
    consumer = KafkaConsumer(
        "order-delivered", bootstrap_servers=bootstrap, group_id="foodflow-aggregator",
        enable_auto_commit=False, auto_offset_reset="earliest",
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
    )
    producer = KafkaProducer(
        bootstrap_servers=bootstrap,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        enable_idempotence=True, acks="all",
    )
    aggregator = Aggregator()
    print(f"aggregator listening on {bootstrap} (window {WINDOW_SECONDS}s)", flush=True)
    try:
        for record in consumer:
            aggregate = aggregator.apply(record.value)
            if aggregate:
                producer.send("order-stats", key=str(aggregate["restaurant_id"]), value=aggregate)
                producer.flush()
                print("flushed:", aggregate, flush=True)
            consumer.commit()
    except KeyboardInterrupt:
        pass
    finally:
        consumer.close()
        producer.close()


if __name__ == "__main__":
    main()
