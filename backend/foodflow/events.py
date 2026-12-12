"""Event envelope shared by every FoodFlow service.

Every message published to Kafka uses this envelope so consumers can
route, deduplicate and validate without knowing producer internals:

    {
      "event_id": "<uuid4>",
      "event_type": "<topic name>",
      "order_id": 123 | null,
      "schema_version": 1,
      "timestamp": "<ISO-8601 UTC>",
      "payload": {...}
    }

event_id is the idempotency key for consumers: a consumer that sees the
same event_id twice must skip the second delivery (at-least-once
delivery + idempotent consumers = effective exactly-once processing).
"""
import json
import uuid
from datetime import datetime, timezone

from . import config


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_event(event_type: str, payload: dict, order_id: int | None = None,
                schema_version: int = 1, event_id: str | None = None) -> dict:
    if event_type not in config.TOPICS and event_type != config.STATS_TOPIC:
        raise ValueError(f"unknown event type: {event_type}")
    return {
        "event_id": event_id or str(uuid.uuid4()),
        "event_type": event_type,
        "order_id": order_id,
        "schema_version": schema_version,
        "timestamp": now_iso(),
        "payload": payload,
    }


def validate_event(event: dict) -> None:
    """Raise ValueError if the envelope is malformed."""
    if not isinstance(event, dict):
        raise ValueError("event must be an object")
    for field in ("event_id", "event_type", "timestamp", "payload"):
        if field not in event:
            raise ValueError(f"missing field: {field}")
    if event["event_type"] not in config.TOPICS and event["event_type"] != config.STATS_TOPIC:
        raise ValueError(f"unknown event type: {event['event_type']}")
    if not isinstance(event["payload"], dict):
        raise ValueError("payload must be an object")
    uuid.UUID(event["event_id"])  # raises if not a uuid
    datetime.fromisoformat(event["timestamp"])  # raises if not ISO-8601


def serialize(event: dict) -> bytes:
    return json.dumps(event).encode("utf-8")


def deserialize(raw: bytes) -> dict:
    return json.loads(raw.decode("utf-8"))
