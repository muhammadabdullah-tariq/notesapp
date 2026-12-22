"""API tests. They run against a real PostgreSQL database (see README)."""
import os
import sys
import time
from pathlib import Path

import pytest

os.environ.setdefault("JWT_SECRET", "test-secret-that-is-at-least-32-bytes")
sys.path.insert(0, str(Path(__file__).parent.parent))
from app import app  # noqa: E402

PASSWORD = "password123"


@pytest.fixture
def client():
    return app.test_client()


def new_user(client):
    """Register a new user. Returns the email and the login header."""
    email = f"test-{time.time_ns()}@example.com"
    res = client.post("/api/register", json={"name": "Test", "email": email, "password": PASSWORD})
    assert res.status_code == 201
    return email, {"Authorization": f"Bearer {res.json['token']}"}


def test_health_reports_database_connected(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json["database"] == "connected"
    assert res.json["served_by"]


def test_register_checks_its_input(client):
    good = {"name": "A", "email": "a@example.com", "password": PASSWORD}
    for bad in ({"name": ""}, {"email": "not-an-email"}, {"password": "short"}, {"password": 12345678}):
        assert client.post("/api/register", json={**good, **bad}).status_code == 400


def test_same_email_cannot_register_twice(client):
    email, _ = new_user(client)
    res = client.post("/api/register", json={"name": "B", "email": email, "password": PASSWORD})
    assert res.status_code == 409


def test_login(client):
    email, _ = new_user(client)
    assert client.post("/api/login", json={"email": email, "password": PASSWORD}).status_code == 200
    assert client.post("/api/login", json={"email": email, "password": "wrong"}).status_code == 401


def test_notes_need_login(client):
    assert client.get("/api/notes").status_code == 401
    assert client.get("/api/notes", headers={"Authorization": "Bearer fake"}).status_code == 401


def test_add_edit_search_and_delete_note(client):
    _, auth = new_user(client)
    note = client.post("/api/notes", json={"text": "Learn Docker"}, headers=auth).json
    client.post("/api/notes", json={"text": "Buy milk", "category": "Personal"}, headers=auth)

    changed = {"text": "Learn Kubernetes", "category": "Work", "pinned": True}
    assert client.put(f"/api/notes/{note['id']}", json=changed, headers=auth).status_code == 200

    notes = client.get("/api/notes", headers=auth).json
    assert [n["text"] for n in notes] == ["Learn Kubernetes", "Buy milk"]  # pinned first
    assert len(client.get("/api/notes?search=kube", headers=auth).json) == 1

    assert client.delete(f"/api/notes/{note['id']}", headers=auth).status_code == 204
    assert client.delete(f"/api/notes/{note['id']}", headers=auth).status_code == 404


def test_invalid_notes_are_rejected(client):
    _, auth = new_user(client)
    for bad in ({"text": "  "}, {"text": "x" * 1001}, {"text": "ok", "category": "Nope"}, {"text": "ok", "pinned": "yes"}):
        assert client.post("/api/notes", json=bad, headers=auth).status_code == 400


def test_users_cannot_touch_each_others_notes(client):
    _, owner = new_user(client)
    _, stranger = new_user(client)
    note = client.post("/api/notes", json={"text": "Private"}, headers=owner).json
    assert client.get("/api/notes", headers=stranger).json == []
    assert client.put(f"/api/notes/{note['id']}", json={"text": "Hacked"}, headers=stranger).status_code == 404
    assert client.delete(f"/api/notes/{note['id']}", headers=stranger).status_code == 404
