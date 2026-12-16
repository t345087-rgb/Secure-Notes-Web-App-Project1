"""Kiểm thử 3 lỗi biên phát hiện trong quá trình rà soát commit 24fe63d."""

import re
import sqlite3

import pytest

from database import get_db, import_legacy


def get_csrf(html: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert match, "Không tìm thấy csrf_token trong HTML"
    return match.group(1)


def test_corrupted_password_hash_rejected_on_import_and_login(app, client, tmp_path):
    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(legacy_db)
    conn.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, password TEXT);
        CREATE TABLE notes (id INTEGER PRIMARY KEY, user_id INTEGER, content TEXT);
        INSERT INTO users VALUES (1, 'broken_user', 'corrupted-hash-value');
    """)
    conn.commit()
    conn.close()

    with app.app_context():
        with pytest.raises(ValueError, match="định dạng bcrypt"):
            import_legacy(legacy_db)

        db = get_db()
        with db:
            db.execute(
                "INSERT INTO users(username, password, role) VALUES (?, ?, ?)",
                ("broken_direct", "corrupted-hash-value", "user"),
            )

    login_page = client.get("/login").get_data(as_text=True)
    res = client.post(
        "/login",
        data={
            "csrf_token": get_csrf(login_page),
            "username": "broken_direct",
            "password": "ValidLongPassword12345!",
        },
    )
    assert res.status_code == 400


def test_multiline_note_exact_2000_chars_crlf_accepted(client):
    reg_page = client.get("/register").get_data(as_text=True)
    client.post(
        "/register",
        data={
            "csrf_token": get_csrf(reg_page),
            "username": "note_tester",
            "password": "ValidLongPassword12345!",
        },
    )
    login_page = client.get("/login").get_data(as_text=True)
    client.post(
        "/login",
        data={
            "csrf_token": get_csrf(login_page),
            "username": "note_tester",
            "password": "ValidLongPassword12345!",
        },
    )

    home_page = client.get("/").get_data(as_text=True)
    multiline_content = "\r\n".join(["x" * 199] * 10) + "y"
    assert len(multiline_content) == 2009
    assert len(multiline_content.replace("\r\n", "\n")) == 2000

    res = client.post(
        "/add_note",
        data={
            "csrf_token": get_csrf(home_page),
            "content": multiline_content,
        },
    )
    assert res.status_code == 303


def test_405_response_includes_allow_header(client):
    res = client.get("/add_note")
    assert res.status_code == 405
    assert "Allow" in res.headers
    assert "POST" in res.headers["Allow"]