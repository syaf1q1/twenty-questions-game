"""The HTTP API through FastAPI's TestClient, addressed to 127.0.0.1 like the real game."""

import pytest
from fastapi.testclient import TestClient

from twenty import llm, settings
from twenty.api import app


@pytest.fixture(scope="module")
def client():
    return TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))


def sign_up(client, n):
    r = client.post("/api/auth/register", json={"email": f"api{n}@example.com", "username": f"api_{n}",
                                                "password": "Secret#123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_health(client):
    assert client.get("/api/health").json() == {"ok": True}


def test_other_host_names_are_refused(client):
    assert client.get("/api/health", headers={"host": "evil.example"}).status_code == 400


def test_other_websites_cannot_post(client):
    r = client.post("/api/auth/login", json={"login": "x", "password": "y"}, headers={"origin": "https://evil.example"})
    assert r.status_code == 403


def test_game_needs_login(client):
    assert client.post("/api/games", json={}).status_code == 401


def test_play_a_turn(client):
    me = sign_up(client, 1)
    game = client.post("/api/games", json={"difficulty": "medium"}, headers=me).json()
    client.post(f"/api/games/{game['id']}/turn", json={"action": "start"}, headers=me)
    r = client.post(f"/api/games/{game['id']}/turn", json={"action": "ask", "text": "Is it big?"}, headers=me)
    assert r.status_code == 200 and r.json()["used"] == 1


def test_rejected_key_gives_424_and_opens_settings(client, monkeypatch):
    me = sign_up(client, 2)
    game = client.post("/api/games", json={}, headers=me).json()
    client.post(f"/api/games/{game['id']}/turn", json={"action": "start"}, headers=me)

    def refuse(system, user):
        raise llm.KeyProblem("OpenAI rejected your API key. Check it in Settings.")
    monkeypatch.setattr(llm, "ask", refuse)
    r = client.post(f"/api/games/{game['id']}/turn", json={"action": "ask", "text": "Is it big?"}, headers=me)
    assert r.status_code == 424 and r.json()["setup"] is True


def test_setup_status_never_returns_the_key(client):
    body = client.get("/api/setup/status").json()
    assert body["configured"] is True
    assert body["key_hint"].endswith("real") and "sk-test" not in body["key_hint"]


def test_setup_is_local_only(client):
    remote = TestClient(app, base_url="http://127.0.0.1", client=("192.168.1.50", 5000))
    assert remote.get("/api/setup/status").status_code == 403
    assert client.post("/api/setup/save", json={"key": "sk-x"}, headers={"origin": "https://evil.example"}).status_code == 403


def test_setup_save_refuses_a_key_that_fails_the_test(client, monkeypatch):
    from fastapi import HTTPException
    from twenty import api

    def bad(key, model):
        raise HTTPException(400, "OpenAI rejected your API key.")
    monkeypatch.setattr(api, "test_key", bad)
    assert client.post("/api/setup/save", json={"key": "sk-wrong"}).status_code == 400
    assert settings.get("OPENAI_API_KEY") == "sk-test-not-real"


def test_forgot_password_answers_the_same_for_unknown_emails(client):
    r = client.post("/api/auth/forgot", json={"email": "nobody@example.com"})
    assert r.status_code == 200 and "dev_temp_password" not in r.json()


def test_unknown_api_path_is_404_not_the_page(client):
    assert client.get("/api/does-not-exist").status_code == 404
