"""Minimal Schema Registry client (Confluent-compatible REST API).

Used by producers/consumers to register a schema and check compatibility
before publishing. Works against a live registry at SCHEMA_REGISTRY_URL;
when no registry is reachable the local JSON-Schema validation in
`validate_locally` is the fallback, and that fallback is what the unit
tests exercise.
"""
import json
import os

import requests


def registry_url() -> str:
    return os.environ.get("SCHEMA_REGISTRY_URL", "http://localhost:8081")


def register_schema(subject: str, schema: dict) -> int:
    resp = requests.post(
        f"{registry_url()}/subjects/{subject}/versions",
        json={"schema": json.dumps(schema)},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()["id"]


def get_latest_schema(subject: str) -> dict:
    resp = requests.get(f"{registry_url()}/subjects/{subject}/versions/latest", timeout=10)
    resp.raise_for_status()
    data = resp.json()
    return {"id": data["id"], "schema": json.loads(data["schema"])}


def check_compatible(subject: str, schema: dict) -> bool:
    resp = requests.post(
        f"{registry_url()}/compatibility/subjects/{subject}/versions/latest",
        json={"schema": json.dumps(schema)},
        timeout=10,
    )
    resp.raise_for_status()
    return bool(resp.json()["is_compatible"])


def validate_locally(schema: dict, event: dict) -> None:
    """Validate an event envelope against a JSON Schema (no registry needed)."""
    import jsonschema

    jsonschema.validate(instance=event, schema=schema)
