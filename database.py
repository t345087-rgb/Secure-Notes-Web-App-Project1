"""SQLite cho Secure Notes. Cơ sở dữ liệu cũ chỉ được mở để đọc khi nhập."""

import re
import sqlite3
from pathlib import Path

from flask import current_app, g

# Bcrypt chỉ hỗ trợ cost từ 04 đến 31 và chuỗi salt+hash dài đúng 53 ký tự Base64 tùy chỉnh
BCRYPT_HASH_RE = re.compile(r"^\$2[aby]\$(?:0[4-9]|[12]\d|3[01])\$[./A-Za-z0-9]{53}$")


def get_db():
    if "db" not in g:
        path = Path(current_app.config["DATABASE"])
        path.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(path, timeout=5)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    get_db().executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('admin', 'user')),
            failed_attempts INTEGER NOT NULL DEFAULT 0,
            lock_until REAL NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            content TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS notes_owner ON notes(user_id, id);
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY NOT NULL,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            expires_at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY,
            at REAL NOT NULL,
            actor INTEGER REFERENCES users(id),
            action TEXT NOT NULL,
            target INTEGER REFERENCES users(id)
        );
    """)
    # Nâng cấp tại chỗ. Không suy đoán thời điểm tạo dữ liệu cũ.
    db = get_db()
    with db:
        db.execute("BEGIN IMMEDIATE")
        for table, fields in {
            "users": ["created REAL", "last_login REAL"],
            "notes": [
                "title TEXT NOT NULL DEFAULT ''",
                "created REAL",
                "updated REAL",
                "pinned INTEGER NOT NULL DEFAULT 0",
            ],
        }.items():
            existing = {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}
            for field in fields:
                if field.split()[0] not in existing:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {field}")


def _iter_validated_users(cursor):
    """Đọc từng bản ghi user từ DB cũ và kiểm tra định dạng bcrypt trước khi ghi."""
    for user_id, username, pw_hash in cursor:
        if not isinstance(pw_hash, str) or not BCRYPT_HASH_RE.fullmatch(pw_hash):
            raise ValueError(
                f"Bản ghi mật khẩu của tài khoản '{username}' không đúng định dạng bcrypt."
            )
        yield (user_id, username, pw_hash)


def import_legacy(path):
    """Chỉ sao chép từ CSDL gốc vào CSDL trống. Mọi tài khoản nhập vào đều là user."""
    db = get_db()
    source = Path(path).resolve()
    if source == Path(current_app.config["DATABASE"]).resolve():
        raise ValueError("Tệp nguồn và đích phải khác nhau.")
    old = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
    try:
        old.execute("BEGIN")
        user_cursor = old.execute("SELECT id, username, password FROM users")
        note_cursor = old.execute("SELECT id, user_id, content FROM notes")

        with db:
            db.execute("BEGIN IMMEDIATE")
            if (
                db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
                or db.execute("SELECT 1 FROM notes LIMIT 1").fetchone()
            ):
                raise ValueError(
                    "Cơ sở dữ liệu đích phải trống. Dừng để bảo vệ dữ liệu."
                )
            users = db.executemany(
                "INSERT INTO users(id, username, password) VALUES (?, ?, ?)",
                _iter_validated_users(user_cursor),
            ).rowcount
            notes = db.executemany(
                "INSERT INTO notes(id, user_id, content) VALUES (?, ?, ?)",
                note_cursor,
            ).rowcount
        return users, notes
    finally:
        old.close()
