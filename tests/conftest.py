import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))


@pytest.fixture()
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("FOODFLOW_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("KAFKA_ENABLED", "0")
    monkeypatch.setenv("RUN_CONSUMERS", "0")
    from foodflow import db

    db.init_all()
    return str(tmp_path)


@pytest.fixture()
def seeded(data_dir):
    from foodflow.seed import seed

    return seed()


@pytest.fixture()
def client(data_dir, seeded):
    from fastapi.testclient import TestClient

    from foodflow.app import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def authed_client(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "customer@foodflow.demo", "password": "demo1234"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def login_as(client, email):
    resp = client.post(
        "/api/auth/login", json={"email": email, "password": "demo1234"})
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]
