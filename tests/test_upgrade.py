import sqlite3
from conftest import login, row, signed_in, submit
from accounts import create_account, MAX_FAILURES
from app import create_app


def test_note_owner_and_pin(app, password, clock):
    a = signed_in(app, "Alice", password)
    b = signed_in(app, "Bob", password)
    submit(a, "/add_note", dict(content="Cũ"))
    clock[0] += 60
    data = dict(title="<i>Riêng</i>", content="Nội dung mới")
    for path in ("/edit_note/1", "/pin/1"):
        assert submit(b, path, data).status_code == 404
        assert submit(a, path, data).status_code == 303
    assert "&lt;i&gt;Riêng" in a.get("/").text
    assert "Riêng" not in b.get("/").text
    assert tuple(row(app, "SELECT pinned,updated-created FROM notes")) == (1, 60)
    submit(a, "/pin/1")
    assert row(app, "SELECT pinned FROM notes")[0] == 0


def test_password_revokes_both_sessions(app, password):
    a = signed_in(app, "Alice", password)
    b = app.test_client()
    login(b, "Alice", password)
    new = password + "x"
    data = dict(current=password, new=new, confirmation=new)
    assert submit(a, "/account", data).status_code == 303
    assert row(app, "SELECT count(*) FROM sessions")[0] == 0
    assert b.get("/account").status_code == 302
    assert login(a, "Alice", password).status_code == 400
    assert login(a, "Alice", new).status_code == 303


def test_password_validation(app, password):
    a = signed_in(app, "Alice", password)
    new = password + "x"
    for old, pw, confirm in [
        ("wrong", new, new),
        (password, password, password),
        (password, new, "wrong"),
        (password, "short", "short"),
    ]:
        assert (
            submit(
                a, "/account", dict(current=old, new=pw, confirmation=confirm)
            ).status_code
            == 400
        )
    assert a.get("/account").status_code == 200


def test_unlock_and_private_events(app, password):
    a = signed_in(app, "Alice", password)
    submit(a, "/add_note", dict(content="private-example"))
    with app.app_context():
        create_account("admin", password, as_admin=True)
    admin = app.test_client()
    login(admin, "admin", password)
    guest = app.test_client()
    for _ in range(MAX_FAILURES):
        login(guest, "Alice", "bad-example")
    assert a.get("/admin?tab=logs").status_code == 403
    assert submit(a, "/unlock/1").status_code == 403
    assert "Mở khóa" in admin.get("/admin").text
    assert submit(admin, "/unlock/1").status_code == 303
    assert login(guest, "Alice", password).status_code == 303
    html = admin.get("/admin?tab=logs&action=unlock").text
    assert "<td>admin</td>" in html and "<td>Alice</td>" in html
    assert "<td>Đăng nhập thành công</td>" not in html
    logs = admin.get("/admin?tab=logs").text
    for secret in (
        password,
        "private-example",
        "bad-example",
        row(app, "SELECT token_hash FROM sessions")[0],
    ):
        assert secret not in logs


def test_new_forms_require_csrf(app, password):
    c = signed_in(app, "Alice", password)
    for path in ("/account", "/unlock/1", "/edit_note/1", "/pin/1"):
        assert c.post(path).status_code == 400


def test_upgrade_twice(app, tmp_path, password):
    path = tmp_path / "old.db"
    with app.app_context():
        hashed = app.extensions["bcrypt"].generate_password_hash(password).decode()
    with sqlite3.connect(path) as db:
        db.executescript("""
        CREATE TABLE users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,password TEXT,role TEXT,failed_attempts INTEGER,lock_until REAL);
        CREATE TABLE notes(id INTEGER PRIMARY KEY,user_id INTEGER,content TEXT);
        INSERT INTO notes VALUES(5,3,'Bản cũ');
        """)
        db.execute("INSERT INTO users VALUES(3,'Alice',?,'admin',0,0)", (hashed,))
    db.close()
    for _ in range(2):
        upgraded = create_app({**app.config, "DATABASE": path})
        c = upgraded.test_client()
        assert login(c, "Alice", password).status_code == 303
        assert "Bản cũ" in c.get("/").text
        assert c.get("/admin").status_code == 200
        assert tuple(row(upgraded, "SELECT id,user_id,created FROM notes")) == (
            5,
            3,
            None,
        )
