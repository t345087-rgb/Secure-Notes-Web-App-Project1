"""Secure Notes – chạy cục bộ với python app.py sau khi tạo .env."""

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
REGISTER_NOTICE = (
    "Nếu thông tin hợp lệ và tên còn trống, tài khoản đã được tạo. Bạn có thể đăng nhập."
)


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
        return render_template(
            "error.html",
            code=400,
            message="Biểu mẫu không hợp lệ hoặc đã hết hạn. Hãy tải lại trang.",
        ), 400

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
            render_template("error.html", code=error.code, message=messages[error.code]),
            error.code,
        )
        if error.code == 405:
            valid_methods = getattr(error, "valid_methods", None) or ["GET", "HEAD", "POST"]
            response.headers["Allow"] = ", ".join(sorted(valid_methods))
        return response

    @app.get("/")
    def home():
        notes = []
        if g.user is not None:
            notes = (
                get_db()
                .execute(
                    "SELECT id, content FROM notes WHERE user_id = ? ORDER BY id DESC",
                    (g.user["id"],),
                )
                .fetchall()
            )
        return render_template("index.html", notes=notes, max_length=MAX_NOTE_LENGTH)

    @app.post("/add_note")
    def add_note():
        if g.user is None:
            return redirect(url_for("login"))
        content = request.form.get("content", "").replace("\r\n", "\n").strip()
        if not 1 <= len(content) <= MAX_NOTE_LENGTH:
            return render_template(
                "error.html", code=400, message="Ghi chú cần từ 1 đến 2.000 ký tự."
            ), 400
        db = get_db()
        with db:
            db.execute(
                "INSERT INTO notes(user_id, content) VALUES (?, ?)", (g.user["id"], content)
            )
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
                "DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, g.user["id"])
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
                """SELECT id, username, role, lock_until > ? AS locked,
                      CASE WHEN lock_until > 0 AND lock_until <= ? THEN 0
                           ELSE failed_attempts END AS attempts
               FROM users ORDER BY id""",
                (t, t),
            )
            .fetchall()
        )
        return render_template("admin.html", users=users)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.user is not None:
            return redirect(url_for("home"))
        if request.method == "POST":
            try:
                create_account(
                    request.form.get("username", "").strip(), request.form.get("password", "")
                )
            except ValueError as exc:
                return render_template("register.html", error=str(exc)), 400
            # Cùng thông báo dù tài khoản mới hay tên đã trùng.
            flash(REGISTER_NOTICE)
            return redirect(url_for("login"), code=303)
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user is not None:
            return redirect(url_for("home"))
        if request.method == "POST":
            user_id = authenticate(
                request.form.get("username", "").strip(), request.form.get("password", "")
            )
            if user_id is None:
                return render_template("login.html", error=LOGIN_ERROR), 400
            start_session(user_id)
            return redirect(url_for("home"), code=303)
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        end_session()
        return redirect(url_for("home"), code=303)

    return app


if __name__ == "__main__":
    app = create_app()
    tls = (app.config["TLS_CERT"], app.config["TLS_KEY"]) if app.config["TLS_CERT"] else None
    app.run(host="127.0.0.1", debug=False, ssl_context=tls)