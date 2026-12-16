import pytest
from conftest import csrf, row, signed_in, submit


def test_owner_only_read_and_delete(app, password):
    a = signed_in(app, "Alice", password)
    b = signed_in(app, "Bob", password)
    for c, msg in [(a, "của Alice"), (b, "của Bob")]:
        assert submit(c, "/add_note", {"content": msg}).status_code == 303
    assert "của Bob" not in a.get("/").text
    assert "của Alice" not in b.get("/").text
    note_a = row(app, "SELECT id FROM notes WHERE content=?", ("của Alice",))[0]
    note_b = row(app, "SELECT id FROM notes WHERE content=?", ("của Bob",))[0]
    # Phiên và token đều hợp lệ, chỉ thay đổi chủ sở hữu của bản ghi được xét.
    assert submit(a, f"/delete_note/{note_b}").status_code == 404
    assert row(app, "SELECT count(*) FROM notes")[0] == 2
    assert submit(a, f"/delete_note/{note_a}").status_code == 303
    assert row(app, "SELECT count(*) FROM notes")[0] == 1
    assert "của Bob" in b.get("/").text and "của Alice" not in a.get("/").text


def test_text_is_escaped_and_bound_as_data(app, password):
    c = signed_in(app, "Alice", password)
    text = "O'Brien & <b>ghi chú</b>"
    assert submit(c, "/add_note", {"content": text}).status_code == 303
    assert row(app, "SELECT content FROM notes")[0] == text
    html = c.get("/").text
    assert "&lt;b&gt;ghi chú&lt;/b&gt;" in html and "<b>ghi chú</b>" not in html


def test_get_does_not_change_state(app, password):
    c = signed_in(app, "Alice", password)
    submit(c, "/add_note", {"content": "Giữ lại"})
    for url in ["/delete_note/1", "/logout", "/add_note"]:
        assert c.get(url).status_code == 405
    assert "Giữ lại" in c.get("/").text
    assert row(app, "SELECT count(*) FROM notes")[0] == 1


@pytest.mark.parametrize("bad_token", [None, "invalid"])
def test_csrf_on_all_forms(app, password, bad_token):
    c = signed_in(app, "Alice", password)
    submit(c, "/add_note", {"content": "Giữ lại"})
    guest = app.test_client()
    data = {"username": "NewUser", "password": password, "content": "Không lưu"}
    if bad_token:
        data["csrf_token"] = bad_token
    for url in ["/register", "/login", "/add_note", "/delete_note/1", "/logout"]:
        actor = guest if url in ("/register", "/login") else c
        response = actor.post(url, data=data)
        assert response.status_code == 400 and "Biểu mẫu" in response.text
    assert row(app, "SELECT COUNT(*) FROM users")[0] == 1
    assert row(app, "SELECT COUNT(*) FROM notes")[0] == 1
    assert "Giữ lại" in c.get("/").text


def test_guest_cannot_modify_notes(app, client, password):
    c = signed_in(app, "Alice", password)
    submit(c, "/add_note", {"content": "Giữ lại"})
    for url in ["/add_note", "/delete_note/1"]:
        r = client.post(url, data={"content": "Không lưu", "csrf_token": csrf(client, "/login")})
        assert r.status_code == 302 and r.location.endswith("/login")
    assert row(app, "SELECT count(*) FROM notes")[0] == 1
    assert "Giữ lại" in c.get("/").text


def test_note_size_and_blank(app, password):
    c = signed_in(app, "Alice", password)
    for msg in ["  ", "a" * 2001]:
        assert submit(c, "/add_note", {"content": msg}).status_code == 400
    assert row(app, "SELECT count(*) FROM notes")[0] == 0
    assert submit(c, "/add_note", {"content": "a" * 2000}).status_code == 303
