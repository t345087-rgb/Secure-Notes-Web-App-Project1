from conftest import login, register, row

from app import LOGIN_ERROR, REGISTER_NOTICE


def state(app):
    return tuple(row(app, "SELECT failed_attempts, lock_until FROM users WHERE username='Alice'"))


def test_lock_boundary_and_new_cycle(app, client, password, clock):
    register(client, "Alice", password)
    for attempt in range(1, 5):
        assert login(client, "Alice", "wrong").status_code == 400
        assert state(app) == (attempt, 0)
    assert login(client, "Alice", "wrong").status_code == 400
    assert state(app) == (5, clock[0] + 60)
    clock[0] += 59
    assert login(client, "Alice", password).status_code == 400
    assert state(app) == (5, clock[0] + 1)
    clock[0] += 1
    assert login(client, "Alice", "wrong").status_code == 400
    assert state(app) == (1, 0)
    assert login(client, "Alice", password).status_code == 303
    assert state(app) == (0, 0)


def test_no_distinct_failure_message_or_status(app, client, password):
    register(client, "Alice", password)
    unknown = login(client, "unknown", "wrong")
    assert LOGIN_ERROR in unknown.text and unknown.status_code == 400
    for _ in range(6):
        denied = login(client, "Alice", "wrong")
        assert denied.status_code == unknown.status_code
        assert LOGIN_ERROR in denied.text
        assert "lần" not in denied.text and "giây" not in denied.text
    assert row(app, "SELECT count(*) FROM sessions")[0] == 0


def test_duplicate_registration_keeps_first_password(app, client, password):
    for pwd in (password, password + "2"):
        r = register(client, "Alice", pwd)
        assert r.status_code == 303 and r.location.endswith("/login")
        assert REGISTER_NOTICE in client.get(r.location).text
    assert row(app, "SELECT count(*) FROM users")[0] == 1
    assert login(client, "Alice", password).status_code == 303


def test_registration_validates_utf8_bytes_and_username(app, client, password):
    for username, pwd in [
        (" ", password),
        ("ab", password),
        ("a" * 41, password),
        ("Alice", "a" * 14),
        ("Alice", " " * 16),
        ("Alice", "á" * 37),
    ]:
        assert register(client, username, pwd).status_code == 400
    assert row(app, "SELECT count(*) FROM users")[0] == 0
    assert register(client, "Alice", "á" * 36).status_code == 303
    assert login(client, "Alice", "á" * 37).status_code == 400
    assert login(client, "Alice", "á" * 36).status_code == 303


def test_same_password_distinct_hashes(app, client, password):
    register(client, "Alice", password)
    register(client, "Bob", password)
    a = row(app, "SELECT password FROM users WHERE username=?", ("Alice",))[0]
    b = row(app, "SELECT password FROM users WHERE username=?", ("Bob",))[0]
    assert a != b and a.startswith("$2b$") and b.startswith("$2b$")
    assert password not in (a, b)


def test_sql_values_use_exact_match(app, client, password):
    register(client, "Alice", password)
    assert login(client, "Alice's", password).status_code == 400
    assert row(app, "SELECT count(*) FROM sessions")[0] == 0
    assert login(client, "Alice", password).status_code == 303


def test_lock_is_per_account(app, client, password):
    register(client, "Alice", password)
    register(client, "Bob", password)
    for _ in range(5):
        login(client, "Alice", "wrong")
    assert login(client, "Bob", password).status_code == 303
    assert state(app)[0] == 5
