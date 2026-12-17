"""Secure Notes – chạy cục bộ với python app.py sau khi tạo .env."""

from datetime import datetime
import os
import secrets
import time
from pathlib import Path

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    g,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_bcrypt import Bcrypt
from flask_wtf.csrf import CSRFError, CSRFProtect

from accounts import (
    EVENTS,
    change_password,
    record,
    SESSION_SECONDS,
    authenticate,
    create_account,
    end_session,
    load_user,
    now,
    register_commands,
    start_session,
)
from database import close_db, get_db, init_db

ROOT = Path(__file__).resolve().parent
MAX_NOTE_LENGTH = 2000
LOGIN_ERROR = "Không thể đăng nhập. Hãy kiểm tra thông tin hoặc thử lại sau."
REGISTER_NOTICE = "Nếu thông tin hợp lệ và tên còn trống, tài khoản đã được tạo. Bạn có thể đăng nhập."


def create_app(test_config=None):
    app = Flask(__name__)
    if test_config is None:
        load_dotenv(ROOT / ".env")
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", ""),
        DATABASE=ROOT / "instance" / "database.db",
        CLOCK=time.time,
        DEBUG=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=SESSION_SECONDS,
        MAX_CONTENT_LENGTH=64 * 1024,
        TLS_CERT=os.environ.get("TLS_CERT"),
        TLS_KEY=os.environ.get("TLS_KEY"),
    )
    if test_config is not None:
        app.config.update(test_config)
    if len((app.config["SECRET_KEY"] or "").strip()) < 32:
        raise RuntimeError(
            "Thiếu khóa ký mới. Chạy python init_env.py hoặc cấu hình SECRET_KEY an toàn."
        )
    if bool(app.config["TLS_CERT"]) != bool(app.config["TLS_KEY"]):
        raise RuntimeError("Cần cấu hình đồng thời TLS_CERT và TLS_KEY.")
    app.config["SESSION_COOKIE_SECURE"] = bool(app.config["TLS_CERT"])

    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
    bcrypt = Bcrypt(app)
    app.extensions["bcrypt"] = bcrypt
    app.extensions["dummy_hash"] = bcrypt.generate_password_hash(secrets.token_hex(24))
    register_commands(app)

    @app.before_request
    def require_secure_transport():
        if app.config["SESSION_COOKIE_SECURE"] and not request.is_secure:
            abort(400)

    app.before_request(load_user)
    CSRFProtect(app)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'self'"
        )
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(CSRFError)
    def csrf_error(_error):
        return (
            render_template(
                "error.html",
                code=400,
                message="Biểu mẫu không hợp lệ hoặc đã hết hạn. Hãy tải lại trang.",
            ),
            400,
        )

    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(413)
    @app.errorhandler(500)
    def error_page(error):
        messages = {
            403: "Bạn không có quyền truy cập trang này.",
            404: "Không tìm thấy trang hoặc ghi chú.",
            405: "Phương thức này không được hỗ trợ.",
            413: "Dữ liệu gửi lên quá lớn.",
            500: "Không thể xử lý yêu cầu. Vui lòng thử lại sau.",
        }
        response = make_response(
            render_template(
                "error.html", code=error.code, message=messages[error.code]
            ),
            error.code,
        )
        if error.code == 405:
            valid_methods = getattr(error, "valid_methods", None) or [
                "GET",
                "HEAD",
                "POST",
            ]
            response.headers["Allow"] = ", ".join(sorted(valid_methods))
        return response

    @app.template_filter("date")
    def date(value):
        return (
            datetime.fromtimestamp(value).strftime("%d/%m/%Y · %H:%M")
            if value is not None
            else "Chưa có dữ liệu"
        )

    @app.get("/")
    def home():
        notes = []
        if g.user is not None:
            notes = (
                get_db()
                .execute(
                    "SELECT * FROM notes WHERE user_id = ? ORDER BY pinned DESC, updated DESC, id DESC",
                    (g.user["id"],),
                )
                .fetchall()
            )
        return render_template("index.html", notes=notes, max_length=MAX_NOTE_LENGTH)

    @app.post("/add_note")
    @app.post("/edit_note/<int:note_id>")
    def add_note(note_id=None):
        if g.user is None:
            return redirect(url_for("login"))
        title = request.form.get("title", "").strip()
        if len(title) > 100:
            return (
                render_template(
                    "error.html", code=400, message="Tiêu đề tối đa 100 ký tự."
                ),
                400,
            )
        content = request.form.get("content", "").replace("\r\n", "\n").strip()
        if not 1 <= len(content) <= MAX_NOTE_LENGTH:
            return (
                render_template(
                    "error.html", code=400, message="Ghi chú cần từ 1 đến 2.000 ký tự."
                ),
                400,
            )
        db = get_db()
        with db:
            t = now()
            uid = g.user["id"]
            if note_id is None:
                db.execute(
                    "INSERT INTO notes(user_id,title,content,created,updated) VALUES(?,?,?,?,?)",
                    (uid, title, content, t, t),
                )
            elif (
                note_id > 2**63 - 1
                or not db.execute(
                    "UPDATE notes SET title=?,content=?,updated=? WHERE id=? AND user_id=?",
                    (title, content, t, note_id, uid),
                ).rowcount
            ):
                abort(404)
        return redirect(url_for("home"), code=303)

    @app.post("/pin/<int:note_id>")
    def pin(note_id):
        if not g.user:
            abort(403)
        db = get_db()
        with db:
            if (
                note_id > 2**63 - 1
                or not db.execute(
                    "UPDATE notes SET pinned=1-pinned WHERE id=? AND user_id=?",
                    (note_id, g.user["id"]),
                ).rowcount
            ):
                abort(404)
        return redirect(url_for("home"), code=303)

    @app.post("/delete_note/<int:note_id>")
    def delete_note(note_id):
        if g.user is None:
            return redirect(url_for("login"))
        if note_id > 2**63 - 1:
            abort(404)
        db = get_db()
        with db:
            deleted = db.execute(
                "DELETE FROM notes WHERE id = ? AND user_id = ?",
                (note_id, g.user["id"]),
            )
            if deleted.rowcount != 1:
                abort(404)
        return redirect(url_for("home"), code=303)

    @app.get("/admin")
    def admin_panel():
        if g.user is None or g.user["role"] != "admin":
            abort(403)
        t = now()
        users = (
            get_db()
            .execute(
                """SELECT id, username, role, last_login, lock_until > ? AS locked,
                      CASE WHEN lock_until > 0 AND lock_until <= ? THEN 0
                           ELSE failed_attempts END AS attempts
               FROM users ORDER BY id""",
                (t, t),
            )
            .fetchall()
        )
        action = request.args.get("action", "")
        logs = None
        if request.args.get("tab") == "logs":
            logs = (
                get_db()
                .execute(
                    """SELECT e.at,e.action,u.username actor,v.username target
                FROM events e LEFT JOIN users u ON e.actor=u.id LEFT JOIN users v ON e.target=v.id
                WHERE ?='' OR e.action=? ORDER BY e.id DESC LIMIT 200""",
                    (action, action),
                )
                .fetchall()
            )
        return render_template(
            "admin.html", users=users, logs=logs, events=EVENTS, action=action
        )

    @app.post("/unlock/<int:uid>")
    def unlock(uid):
        if not g.user or g.user["role"] != "admin":
            abort(403)
        db = get_db()
        with db:
            if (
                uid > 2**63 - 1
                or not db.execute(
                    "UPDATE users SET lock_until=0,failed_attempts=0 WHERE id=? AND lock_until>?",
                    (uid, now()),
                ).rowcount
            ):
                abort(404)
            record("unlock", g.user["id"], uid)
        return redirect(url_for("admin_panel"), code=303)

    @app.route("/account", methods=["GET", "POST"])
    def account():
        if not g.user:
            return redirect(url_for("login"))
        if request.method == "POST":
            error = change_password(
                *(request.form.get(k, "") for k in ("current", "new", "confirmation"))
            )
            if error:
                return render_template("account.html", error=error), 400
            flash("Đã đổi mật khẩu và đăng xuất trên mọi thiết bị. Hãy đăng nhập lại.")
            return redirect(url_for("login"), code=303)
        return render_template("account.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.user is not None:
            return redirect(url_for("home"))
        if request.method == "POST":
            try:
                create_account(
                    request.form.get("username", "").strip(),
                    request.form.get("password", ""),
                )
            except ValueError as exc:
                return render_template("login.html", error=str(exc)), 400
            # Cùng thông báo dù tài khoản mới hay tên đã trùng.
            flash(REGISTER_NOTICE)
            return redirect(url_for("login"), code=303)
        return render_template("login.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user is not None:
            return redirect(url_for("home"))
        if request.method == "POST":
            verified = authenticate(
                request.form.get("username", "").strip(),
                request.form.get("password", ""),
            )
            if not verified or not start_session(*verified):
                return render_template("login.html", error=LOGIN_ERROR), 400
            return redirect(url_for("home"), code=303)
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        end_session()
        return redirect(url_for("home"), code=303)

    return app


if __name__ == "__main__":
    app = create_app()
    tls = (
        (app.config["TLS_CERT"], app.config["TLS_KEY"])
        if app.config["TLS_CERT"]
        else None
    )
    app.run(host="127.0.0.1", debug=False, ssl_context=tls)
