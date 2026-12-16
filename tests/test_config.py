import secrets
import sqlite3

import pytest
from conftest import login, row

from app import create_app
from init_env import init_env


def test_key_generated_once_without_overwrite(tmp_path):
    path = tmp_path / ".env"
    assert init_env(path)
    first = path.read_bytes()
    assert not init_env(path)
    assert path.read_bytes() == first and len(first) >= 64
    assert init_env(tmp_path / "another") and (tmp_path / "another").read_bytes() != first


def test_insecure_config_stops_before_startup(tmp_path):
    with pytest.raises(RuntimeError):
        create_app({"SECRET_KEY": "", "DATABASE": tmp_path / "missing.db"})
    with pytest.raises(RuntimeError):
        create_app(
            {
                "SECRET_KEY": secrets.token_hex(32),
                "DATABASE": tmp_path / "missing.db",
                "TLS_CERT": "site.crt",
                "TLS_KEY": "",
            }
        )
    assert not (tmp_path / "missing.db").exists()


def test_headers_and_cookie_in_local_mode(app, client):
    assert not app.debug
    r = client.get("/login")
    cookie = r.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Secure;" not in cookie
    assert r.headers["Cache-Control"] == "no-store"
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_https_profile(app):
    https = create_app(
        {**app.config, "TLS_CERT": "local.crt", "TLS_KEY": "local.key"}
    ).test_client()
    assert https.get("/login").status_code == 400
    r = https.get("/login", base_url="https://localhost")
    assert r.status_code == 200 and "Secure;" in r.headers["Set-Cookie"]


def test_legacy_import_preserves_notes_but_not_privileges(app, client, tmp_path, password):
    source = tmp_path / "legacy.db"
    old = sqlite3.connect(source)
    hashed = app.extensions["bcrypt"].generate_password_hash(password).decode()
    with old:
        old.execute("CREATE TABLE users(id,username,password,role)")
        old.execute("CREATE TABLE notes(id,user_id,content)")
        old.execute("INSERT INTO users VALUES(7,?,?,?)", ("teacher", hashed, "admin"))
        old.execute("INSERT INTO notes VALUES(12,7,?)", ("Ghi chú từ bản trước",))
    old.close()
    original = source.read_bytes()
    runner = app.test_cli_runner()
    result = runner.invoke(args=["import-legacy", str(source)])
    assert result.exit_code == 0
    assert source.read_bytes() == original
    assert row(app, "SELECT role FROM users WHERE id=7")[0] == "user"
    assert login(client, "teacher", password).status_code == 303
    assert client.get("/admin").status_code == 403
    assert "Ghi chú từ bản trước" in client.get("/").text
    assert runner.invoke(args=["import-legacy", str(source)]).exit_code != 0
    assert row(app, "SELECT count(*) FROM notes")[0] == 1


def test_import_rolls_back_if_inconsistent(app, tmp_path):
    source = tmp_path / "invalid.db"
    old = sqlite3.connect(source)
    valid_bcrypt = "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj4J/HS.i8m."
    with old:
        old.execute("CREATE TABLE users(id,username,password)")
        old.execute("CREATE TABLE notes(id,user_id,content)")
        old.execute("INSERT INTO users VALUES(1,'Alice',?)", (valid_bcrypt,))
        old.execute("INSERT INTO notes VALUES(1,2,'missing owner')")
    old.close()
    result = app.test_cli_runner().invoke(args=["import-legacy", str(source)])
    assert result.exit_code != 0
    assert "Không thể nhập dữ liệu" in result.output
    assert row(app, "SELECT count(*) FROM users")[0] == 0