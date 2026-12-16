from conftest import login, register, row, signed_in, submit

from accounts import SESSION_SECONDS
from app import create_app
from database import get_db


def test_public_registration_only_creates_users(app, client, password):
    assert register(client, "admin", password, role="admin").status_code == 303
    assert row(app, "SELECT role FROM users")[0] == "user"
    assert client.get("/admin").status_code == 403
    assert login(client, "admin", password).status_code == 303
    assert client.get("/admin").status_code == 403


def test_admin_cli_does_not_promote_existing_account(app, client, password):
    register(client, "student", password)
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--username", "student"], input=f"{password}\n{password}\n"
    )
    assert result.exit_code != 0
    assert row(app, "SELECT role FROM users")[0] == "user"


def test_admin_access_redaction_and_revocation(app, client, password):
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--username", "teacher"], input=f"{password}\n{password}\n"
    )
    assert result.exit_code == 0 and password not in result.output
    assert login(client, "teacher", password).status_code == 303
    response = client.get("/admin")
    hashed = row(app, "SELECT password FROM users")[0]
    assert response.status_code == 200 and "Quản lý tài khoản" in response.text
    assert hashed not in response.text and password not in response.text
    with app.app_context(), get_db() as db:
        db.execute("UPDATE users SET role='user' WHERE username='teacher'")
    assert client.get("/admin").status_code == 403


def test_logout_revokes_server_session(app, password):
    c = signed_in(app, "Alice", password)
    assert row(app, "SELECT count(*) FROM sessions")[0] == 1
    with c.session_transaction() as session:
        assert "role" not in session and "user_id" not in session and "sid" in session
    assert submit(c, "/logout").status_code == 303
    assert row(app, "SELECT count(*) FROM sessions")[0] == 0
    assert "Alice" not in c.get("/").text


def test_session_expiration(app, password, clock):
    c = signed_in(app, "Alice", password)
    clock[0] += SESSION_SECONDS
    assert "Alice" not in c.get("/").text


def test_secret_rotation_invalidates_old_session(app, password):
    import secrets

    c = signed_in(app, "Alice", password)
    old_cookie = c.get_cookie("session")
    new = create_app({**app.config, "SECRET_KEY": secrets.token_hex(32)}).test_client()
    new.set_cookie("session", old_cookie.value)
    assert "Alice" not in new.get("/").text
