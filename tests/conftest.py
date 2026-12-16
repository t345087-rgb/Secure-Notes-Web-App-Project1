import re
import secrets

import pytest

from app import create_app
from database import get_db


@pytest.fixture
def clock():
    # Không cần đợi 60 giây thật để kiểm tra ranh giới thời gian.
    return [1_800_000_000.0]


@pytest.fixture
def app(tmp_path, clock):
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": secrets.token_hex(32),
            "DATABASE": tmp_path / "test.db",
            "CLOCK": lambda: clock[0],
            "BCRYPT_LOG_ROUNDS": 4,  # Chỉ dùng trong kiểm thử.
            "TLS_CERT": "",
            "TLS_KEY": "",
        }
    )


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def password():
    return secrets.token_urlsafe(24)


def row(app, sql, params=()):
    with app.app_context():
        return get_db().execute(sql, params).fetchone()


def csrf(client, page="/"):
    response = client.get(page)
    assert response.status_code == 200
    token = re.search(r'name="csrf_token" value="([^"]+)"', response.text)
    assert token, f"Chưa có token tại {page}"
    return token[1]


def submit(client, path, data=None):
    page = path if path in ("/register", "/login") else "/"
    return client.post(path, data={**(data or {}), "csrf_token": csrf(client, page)})


def register(client, username, password, **extra):
    return submit(client, "/register", dict(username=username, password=password, **extra))


def login(client, username, password):
    return submit(client, "/login", {"username": username, "password": password})


def signed_in(app, name, password):
    client = app.test_client()
    assert register(client, name, password).status_code == 303
    assert login(client, name, password).status_code == 303
    return client
