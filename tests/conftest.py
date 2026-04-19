"""Pytest fixtures for the reminders app."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app, init_db  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(db_path)
    application = create_app(db_path=db_path, testing=True)
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


def _grab_csrf(client, url: str) -> str:
    resp = client.get(url)
    html = resp.get_data(as_text=True)
    marker = 'name="_csrf" value="'
    i = html.find(marker)
    assert i != -1, f"no csrf token on {url}"
    start = i + len(marker)
    end = html.find('"', start)
    return html[start:end]


@pytest.fixture()
def register_and_login(client):
    def _do(username: str = "alice", password: str = "password123"):
        token = _grab_csrf(client, "/register")
        r = client.post(
            "/register",
            data={"username": username, "password": password, "_csrf": token},
            follow_redirects=False,
        )
        assert r.status_code in (302, 303), r.get_data(as_text=True)

        token = _grab_csrf(client, "/login")
        r = client.post(
            "/login",
            data={"username": username, "password": password, "_csrf": token},
            follow_redirects=False,
        )
        assert r.status_code in (302, 303), r.get_data(as_text=True)
        return username
    return _do


@pytest.fixture()
def csrf(client):
    def _get(url: str = "/") -> str:
        return _grab_csrf(client, url)
    return _get
