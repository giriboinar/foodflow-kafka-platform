from foodflow import events
from foodflow.security import hash_password, verify_password


def test_password_hash_and_verify():
    digest, salt = hash_password("demo1234")
    assert verify_password("demo1234", digest, salt) is True
    assert verify_password("wrong", digest, salt) is False


def test_hashes_differ_per_user():
    d1, s1 = hash_password("same-password")
    d2, s2 = hash_password("same-password")
    assert (d1, s1) != (d2, s2)


def test_event_envelope_round_trip():
    event = events.build_event("order-created", {"order_id": 1}, order_id=1)
    events.validate_event(event)
    assert events.deserialize(events.serialize(event)) == event


def test_event_rejects_unknown_type():
    with __import__("pytest").raises(ValueError, match="unknown event type"):
        events.build_event("not-a-topic", {})


def test_event_rejects_missing_fields():
    with __import__("pytest").raises(ValueError, match="missing field"):
        events.validate_event({"event_type": "order-created"})
