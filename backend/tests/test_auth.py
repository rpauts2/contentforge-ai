from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api.auth import require_admin
from app.core import config


def _make_app() -> FastAPI:
    app = FastAPI()

    @app.post("/protected", dependencies=[Depends(require_admin)])
    def protected() -> dict:
        return {"ok": True}

    return app


def test_admin_dependency_noop_when_token_unset(monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "admin_api_token", "")
    client = TestClient(_make_app())
    res = client.post("/protected")
    assert res.status_code == 200


def test_admin_dependency_rejects_without_token(monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "admin_api_token", "secret-1")
    client = TestClient(_make_app())
    res = client.post("/protected")
    assert res.status_code == 401
    assert "missing" in res.json()["detail"].lower()


def test_admin_dependency_rejects_wrong_token(monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "admin_api_token", "secret-1")
    client = TestClient(_make_app())
    res = client.post("/protected", headers={"Authorization": "Bearer nope"})
    assert res.status_code == 401


def test_admin_dependency_accepts_valid_token(monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "admin_api_token", "secret-1")
    client = TestClient(_make_app())
    res = client.post("/protected", headers={"Authorization": "Bearer secret-1"})
    assert res.status_code == 200
