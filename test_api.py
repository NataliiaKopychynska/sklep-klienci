"""
Testy API (pytest) - po jednym teście na każde żądanie + testy negatywne.
Uruchomienie:  pytest -v
"""

import pytest
from fastapi.testclient import TestClient

import api

client = TestClient(api.app)

NEW_CLIENT = {
    "first_name": "Jan",
    "last_name": "Kowalski",
    "email": "jan@example.com",
    "phone": "+48123456789",
}


@pytest.fixture(autouse=True)
def clean_db():
    """Przed każdym testem czyścimy bazę klientów."""
    api.CLIENTS.clear()
    api._next_id = 1


def get_token() -> str:
    r = client.post("/token", json={"username": "admin", "password": "admin123"})
    return r.json()["access_token"]


def auth() -> dict:
    return {"Authorization": f"Bearer {get_token()}"}


# --- POST /token ---------------------------------------------------------
def test_login_ok():
    r = client.post("/token", json={"username": "admin", "password": "admin123"})
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"


def test_login_wrong_password():
    r = client.post("/token", json={"username": "admin", "password": "zlehaslo"})
    assert r.status_code == 401


# --- GET /clients --------------------------------------------------------
def test_list_clients_ok():
    r = client.get("/clients", headers=auth())
    assert r.status_code == 200
    assert r.json() == []


def test_list_clients_without_token():
    r = client.get("/clients")
    assert r.status_code == 401


def test_list_clients_fake_token():
    r = client.get("/clients", headers={"Authorization": "Bearer falszywy.token.jwt"})
    assert r.status_code == 401


# --- POST /clients -------------------------------------------------------
def test_add_client_ok():
    r = client.post("/clients", json=NEW_CLIENT, headers=auth())
    assert r.status_code == 201
    assert r.json()["id"] == 1
    # klient jest widoczny na liście
    assert len(client.get("/clients", headers=auth()).json()) == 1


def test_add_client_invalid_email():
    bad = {**NEW_CLIENT, "email": "to-nie-jest-email"}
    r = client.post("/clients", json=bad, headers=auth())
    assert r.status_code == 422


def test_add_client_invalid_phone():
    bad = {**NEW_CLIENT, "phone": "abc"}
    r = client.post("/clients", json=bad, headers=auth())
    assert r.status_code == 422


def test_add_client_duplicate_email():
    client.post("/clients", json=NEW_CLIENT, headers=auth())
    r = client.post("/clients", json=NEW_CLIENT, headers=auth())
    assert r.status_code == 409
