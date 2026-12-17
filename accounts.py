"""Mật khẩu, khóa đăng nhập và quản lý phiên. Các mốc thời gian tính bằng giây."""

import hashlib
import re
import secrets
import sqlite3

import click
from flask import current_app, g, session

from database import get_db, import_legacy

MAX_FAILURES = 5
LOCK_SECONDS = 60
SESSION_SECONDS = 30 * 60
MIN_PASSWORD = 15
MAX_PASSWORD_BYTES = 72


def now():
    return current_app.config["CLOCK"]()


def validate_account(username, password):
    if not re.fullmatch(r"[\w.-]{3,40}", username):
        return "Tên đăng nhập cần 3–40 ký tự, gồm chữ, số, dấu chấm, gạch ngang hoặc gạch dưới."
    return validate_password(password)


def validate_password(password):
    if (
        len(password) < MIN_PASSWORD
        or not password.strip()
        or len(password.encode("utf-8")) > MAX_PASSWORD_BYTES
    ):
        return "Mật khẩu cần ít nhất 15 ký tự, tối đa 72 byte UTF-8 và không được chỉ gồm khoảng trắng."
    return None


def create_account(username, password, *, as_admin=False):
    """Chỉ CLI quản trị truyền as_admin=True. Không lấy vai trò từ biểu mẫu."""
    error = validate_account(username, password)
    if error:
        raise ValueError(error)
    hashed = current_app.extensions["bcrypt"].generate_password_hash(password).decode()
    db = get_db()
    with db:
        result = db.execute(
            """INSERT INTO users(username, password, role, created) VALUES (?, ?, ?, ?)
               ON CONFLICT(username) DO NOTHING""",
            (username, hashed, "admin" if as_admin else "user", now()),
        )
    return result.rowcount == 1


EVENTS = {
    "login": "Đăng nhập thành công",
    "failed": "Đăng nhập thất bại",
    "locked": "Tạm khóa tài khoản",
    "unlock": "Mở khóa tài khoản",
    "password": "Đổi mật khẩu thành công",
    "denied": "Đổi mật khẩu thất bại",
    "logout": "Đăng xuất",
}


def record(action, actor, target=None):
    # Ghi trong cùng giao dịch với thao tác, chỉ lưu mã sự kiện và ID.
    get_db().execute(
        "INSERT INTO events(at,actor,action,target) VALUES(?,?,?,?)",
        (now(), actor, action, target),
    )


def authenticate(username, password, *, changing=False):
    db = get_db()
    user = db.execute(
        "SELECT id, password, lock_until FROM users WHERE username = ?", (username,)
    ).fetchone()
    # Thực hiện một phép kiểm tra bcrypt ngay cả khi tài khoản không tồn tại.
    usable = bool(password) and len(password.encode("utf-8")) <= MAX_PASSWORD_BYTES
    dummy = current_app.extensions["dummy_hash"]
    known = user is not None and user["lock_until"] <= now()
    target_hash = user["password"] if known and usable else dummy
    candidate_pw = password if usable else "invalid"

    try:
        valid = bool(target_hash) and current_app.extensions[
            "bcrypt"
        ].check_password_hash(target_hash, candidate_pw)
    except ValueError:
        # Bản ghi mật khẩu cũ bị hỏng/sai định dạng: chạy dummy hash giữ timing đồng đều và từ chối đăng nhập.
        current_app.extensions["bcrypt"].check_password_hash(dummy, "invalid")
        valid = False

    failure = "denied" if changing else "failed"
    if not known:
        with db:
            record(failure, user["id"] if user else None)
        return None

    # Không giữ khóa ghi SQLite trong lúc chạy bcrypt. Đọc lại bộ đếm trong giao dịch.
    with db:
        db.execute("BEGIN IMMEDIATE")
        state = db.execute(
            "SELECT failed_attempts, lock_until FROM users WHERE id = ? AND password = ?",
            (user["id"], user["password"]),
        ).fetchone()
        t = now()
        if state is None or state["lock_until"] > t:
            return None
        if valid and usable:
            db.execute(
                "UPDATE users SET failed_attempts=0, lock_until=0 WHERE id=?",
                (user["id"],),
            )
            return user["id"], user["password"]
        # Hết hạn khóa thì lần sai tiếp theo là lần 1 của chu kỳ mới.
        count = 1 if state["lock_until"] else state["failed_attempts"] + 1
        until = t + LOCK_SECONDS if count >= MAX_FAILURES else 0
        db.execute(
            "UPDATE users SET failed_attempts=?, lock_until=? WHERE id=?",
            (count, until, user["id"]),
        )
        record(failure, user["id"])
        if until:
            record("locked", user["id"])
            current_app.logger.warning(
                "Account temporarily locked: user_id=%d", user["id"]
            )
    return None


def token_hash():
    return hashlib.sha256(session["sid"].encode()).hexdigest()


def load_user():
    """Chỉ lấy danh tính và vai trò hiện tại từ DB, kể cả sau khi đổi quyền."""
    g.user = None
    if "sid" in session:
        g.user = (
            get_db()
            .execute(
                """SELECT u.id, u.username, u.role, u.created, u.last_login FROM sessions s JOIN users u ON s.user_id=u.id
               WHERE s.token_hash = ? AND s.expires_at > ?""",
                (token_hash(), now()),
            )
            .fetchone()
        )
        if g.user is None:
            session.clear()


def end_session():
    if "sid" in session:
        db = get_db()
        with db:
            if (
                db.execute(
                    "DELETE FROM sessions WHERE token_hash=?", (token_hash(),)
                ).rowcount
                and g.user
            ):
                record("logout", g.user["id"])
    session.clear()


def start_session(user_id, verified_hash):
    end_session()
    session["sid"] = secrets.token_urlsafe(32)
    db = get_db()
    t = now()
    with db:
        # Không tạo phiên từ mật khẩu vừa bị thay đổi ở yêu cầu khác.
        if not db.execute(
            "UPDATE users SET last_login=? WHERE id=? AND password=? AND lock_until<=?",
            (t, user_id, verified_hash, t),
        ).rowcount:
            session.clear()
            return False
        record("login", user_id)
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (t,))
        db.execute(
            "INSERT INTO sessions(token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (token_hash(), user_id, t + SESSION_SECONDS),
        )

    return True


def change_password(current, new, confirmation):
    error = validate_password(new)
    if error:
        return error
    if new != confirmation or new == current:
        return "Mật khẩu mới phải khác mật khẩu cũ và khớp với phần xác nhận."
    verified = authenticate(g.user["username"], current, changing=True)
    if not verified:
        return "Không xác minh được mật khẩu hiện tại. Vui lòng thử lại sau."
    uid, old = verified
    hashed = current_app.extensions["bcrypt"].generate_password_hash(new).decode()
    db = get_db()
    with db:
        result = db.execute(
            """UPDATE users SET password=? WHERE id=? AND password=?
            AND EXISTS (SELECT 1 FROM sessions WHERE user_id=? AND token_hash=? AND expires_at>?)""",
            (hashed, uid, old, uid, token_hash(), now()),
        )
        if not result.rowcount:
            return "Phiên đã thay đổi. Hãy đăng nhập lại."
        db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
        record("password", uid)
    session.clear()
    return None


def register_commands(app):
    @app.cli.command("create-admin")
    @click.option("--username", prompt="Tên quản trị viên mới")
    def create_admin(username):
        """Tạo một admin mới từ máy chủ. Không nâng quyền tài khoản có sẵn."""
        password = click.prompt(
            "Mật khẩu mới", hide_input=True, confirmation_prompt="Nhập lại mật khẩu"
        )
        try:
            created = create_account(username.strip(), password, as_admin=True)
        except ValueError as exc:
            raise click.ClickException(str(exc)) from exc
        if not created:
            raise click.ClickException(
                "Tên đã tồn tại. Hãy chọn tên mới, chưa được đăng ký."
            )
        click.echo("Đã tạo quản trị viên.")

    @app.cli.command("import-legacy")
    @click.argument("source", type=click.Path(exists=True, dir_okay=False))
    def import_command(source):
        """Nhập tài khoản và ghi chú từ database.db cũ vào DB mới trống."""
        try:
            users, notes = import_legacy(source)
        except ValueError as exc:
            raise click.ClickException(str(exc)) from exc
        except sqlite3.Error as exc:
            raise click.ClickException(
                "Không thể nhập dữ liệu. Kiểm tra tệp và cấu trúc gốc."
            ) from exc
        click.echo(
            f"Đã nhập {users} tài khoản thường và {notes} ghi chú. Hãy tạo admin riêng."
        )
