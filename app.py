"""
Reminders demo app.

DevSecOps defaults applied:
- Parameterized SQL queries (no string concat)
- Password hashing via werkzeug (pbkdf2:sha256, per-user salt)
- Signed, HttpOnly, SameSite=Lax session cookies
- CSRF tokens on all state-changing POSTs
- Strict Content-Security-Policy (no inline JS/CSS)
- Security headers: X-Content-Type-Options, X-Frame-Options, Referrer-Policy
- Input validation + length limits
- Per-row authorization (user can only access their own reminders)
- Structured logging with request id
- Debug mode OFF by default; SECRET_KEY required via env for production
"""
from __future__ import annotations

import logging
import os
import secrets
import sqlite3
import uuid
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any, Optional

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB = BASE_DIR / "reminders.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"

MAX_TEXT_LEN = 1000
MAX_TAG_LEN = 50
MIN_PASSWORD_LEN = 8
MIN_USERNAME_LEN = 3
MAX_USERNAME_LEN = 40

# ---------------------------------------------------------------------------
# Logging (structured-ish, with request id)
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format='{"ts":"%(asctime)s","level":"%(levelname)s","msg":"%(message)s"}',
)
log = logging.getLogger("reminders")


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(g.db_path, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_e: Optional[BaseException] = None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def current_user() -> Optional[sqlite3.Row]:
    uid = session.get("user_id")
    if uid is None:
        return None
    row = get_db().execute(
        "SELECT id, username FROM users WHERE id = ?", (uid,)
    ).fetchone()
    return row


# ---------------------------------------------------------------------------
# CSRF
# ---------------------------------------------------------------------------
def ensure_csrf_token() -> str:
    token = session.get("_csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf"] = token
    return token


def verify_csrf() -> None:
    submitted = request.form.get("_csrf", "")
    expected = session.get("_csrf", "")
    if not expected or not secrets.compare_digest(submitted, expected):
        log.warning("CSRF token mismatch on %s", request.path)
        abort(400, description="CSRF token invalid")


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------
def create_app(db_path: Optional[Path] = None, testing: bool = False) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # SECRET_KEY: in production MUST be provided via env var.
    # For the demo, we generate one per-process if absent (sessions wiped on restart).
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    # Set SESSION_COOKIE_SECURE=1 in env when serving over HTTPS
    app.config["SESSION_COOKIE_SECURE"] = (
        os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
    )
    app.config["TESTING"] = testing

    db_file = db_path or Path(os.environ.get("DATABASE_PATH", str(DEFAULT_DB)))

    @app.before_request
    def _before():
        g.db_path = db_file
        g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        log.info(
            "req id=%s method=%s path=%s ip=%s",
            g.request_id,
            request.method,
            request.path,
            request.remote_addr,
        )

    @app.teardown_appcontext
    def _teardown(exc):
        close_db(exc)

    @app.after_request
    def _security_headers(resp):
        # Strict CSP: templates use only self-hosted CSS, no inline script/style.
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self'; "
            "script-src 'self'; "
            "img-src 'self' data:; "
            "form-action 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'"
        )
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        resp.headers["X-Request-ID"] = getattr(g, "request_id", "-")
        return resp

    # Make CSRF token and current user available to all templates
    @app.context_processor
    def _inject():
        return {"csrf_token": ensure_csrf_token(), "current_user": current_user()}

    # -------------------------- Routes: auth --------------------------------
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            verify_csrf()
            username = (request.form.get("username") or "").strip()
            password = request.form.get("password") or ""
            err = _validate_registration(username, password)
            if err:
                flash(err, "error")
                return render_template("register.html"), 400
            db = get_db()
            try:
                db.execute(
                    "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                    (username, generate_password_hash(password)),
                )
                db.commit()
            except sqlite3.IntegrityError:
                flash("Gebruikersnaam is al in gebruik.", "error")
                return render_template("register.html"), 400
            flash("Account aangemaakt — log nu in.", "success")
            return redirect(url_for("login"))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            verify_csrf()
            username = (request.form.get("username") or "").strip()
            password = request.form.get("password") or ""
            user = get_db().execute(
                "SELECT id, username, password_hash FROM users WHERE username = ?",
                (username,),
            ).fetchone()
            # Always run check_password_hash even when user is None to reduce
            # timing oracle for username enumeration.
            dummy_hash = (
                "pbkdf2:sha256:600000$dummy$"
                "0000000000000000000000000000000000000000000000000000000000000000"
            )
            ok = check_password_hash(
                user["password_hash"] if user else dummy_hash, password
            )
            if not user or not ok:
                log.info("failed login user=%r", username)
                flash("Ongeldige inloggegevens.", "error")
                return render_template("login.html"), 401
            # Rotate session to prevent session fixation
            session.clear()
            session["user_id"] = user["id"]
            session["_csrf"] = secrets.token_urlsafe(32)
            log.info("login success user_id=%s", user["id"])
            nxt = request.args.get("next", "")
            if nxt.startswith("/") and not nxt.startswith("//"):
                return redirect(nxt)
            return redirect(url_for("index"))
        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    def logout():
        verify_csrf()
        session.clear()
        return redirect(url_for("login"))

    # ---------------------- Routes: reminders CRUD --------------------------
    @app.route("/", methods=["GET"])
    @login_required
    def index():
        q = (request.args.get("q") or "").strip()
        tag = (request.args.get("tag") or "").strip()
        user = current_user()
        db = get_db()

        sql = "SELECT id, text, remind_at, tag, created_at FROM reminders WHERE user_id = ?"
        params: list[Any] = [user["id"]]
        if q:
            sql += " AND text LIKE ?"
            params.append(f"%{q}%")
        if tag:
            sql += " AND tag = ?"
            params.append(tag)
        sql += " ORDER BY COALESCE(remind_at, created_at) DESC, id DESC"

        rows = db.execute(sql, params).fetchall()

        tags = [
            r["tag"]
            for r in db.execute(
                "SELECT DISTINCT tag FROM reminders "
                "WHERE user_id = ? AND tag IS NOT NULL AND tag != '' ORDER BY tag",
                (user["id"],),
            ).fetchall()
        ]
        return render_template(
            "reminders.html", reminders=rows, q=q, tag=tag, tags=tags
        )

    @app.route("/reminders", methods=["POST"])
    @login_required
    def create_reminder():
        verify_csrf()
        user = current_user()
        text, remind_at, tag, err = _parse_reminder_form(request.form)
        if err:
            flash(err, "error")
            return redirect(url_for("index"))
        db = get_db()
        db.execute(
            "INSERT INTO reminders (user_id, text, remind_at, tag) VALUES (?, ?, ?, ?)",
            (user["id"], text, remind_at, tag),
        )
        db.commit()
        flash("Herinnering toegevoegd.", "success")
        return redirect(url_for("index"))

    @app.route("/reminders/<int:rid>/edit", methods=["GET", "POST"])
    @login_required
    def edit_reminder(rid: int):
        user = current_user()
        db = get_db()
        row = db.execute(
            "SELECT id, text, remind_at, tag FROM reminders "
            "WHERE id = ? AND user_id = ?",
            (rid, user["id"]),
        ).fetchone()
        if row is None:
            abort(404)

        if request.method == "POST":
            verify_csrf()
            text, remind_at, tag, err = _parse_reminder_form(request.form)
            if err:
                flash(err, "error")
                return render_template("edit.html", reminder=row), 400
            db.execute(
                "UPDATE reminders SET text = ?, remind_at = ?, tag = ?, "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND user_id = ?",
                (text, remind_at, tag, rid, user["id"]),
            )
            db.commit()
            flash("Herinnering bijgewerkt.", "success")
            return redirect(url_for("index"))
        return render_template("edit.html", reminder=row)

    @app.route("/reminders/<int:rid>/delete", methods=["POST"])
    @login_required
    def delete_reminder(rid: int):
        verify_csrf()
        user = current_user()
        db = get_db()
        cur = db.execute(
            "DELETE FROM reminders WHERE id = ? AND user_id = ?",
            (rid, user["id"]),
        )
        db.commit()
        if cur.rowcount == 0:
            abort(404)
        flash("Herinnering verwijderd.", "success")
        return redirect(url_for("index"))

    # ---------------------- Error handlers ----------------------------------
    @app.errorhandler(400)
    def _bad(e):
        return render_template("error.html", code=400, message=str(e.description)), 400

    @app.errorhandler(404)
    def _nf(_e):
        return render_template("error.html", code=404, message="Niet gevonden"), 404

    # Initialise DB on startup if missing
    if not Path(db_file).exists():
        init_db(Path(db_file))
        log.info("initialised database at %s", db_file)

    return app


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------
def _validate_registration(username: str, password: str) -> Optional[str]:
    if not (MIN_USERNAME_LEN <= len(username) <= MAX_USERNAME_LEN):
        return (
            f"Gebruikersnaam moet tussen {MIN_USERNAME_LEN} en "
            f"{MAX_USERNAME_LEN} tekens zijn."
        )
    if not all(c.isalnum() or c in "_-." for c in username):
        return "Gebruikersnaam mag alleen letters, cijfers, _ - . bevatten."
    if len(password) < MIN_PASSWORD_LEN:
        return f"Wachtwoord moet minimaal {MIN_PASSWORD_LEN} tekens lang zijn."
    return None


def _parse_reminder_form(form) -> tuple[str, Optional[str], Optional[str], Optional[str]]:
    text = (form.get("text") or "").strip()
    remind_at_raw = (form.get("remind_at") or "").strip()
    tag = (form.get("tag") or "").strip() or None

    if not text:
        return "", None, None, "Tekst is verplicht."
    if len(text) > MAX_TEXT_LEN:
        return "", None, None, f"Tekst mag maximaal {MAX_TEXT_LEN} tekens zijn."
    if tag and len(tag) > MAX_TAG_LEN:
        return "", None, None, f"Tag mag maximaal {MAX_TAG_LEN} tekens zijn."

    remind_at: Optional[str] = None
    if remind_at_raw:
        try:
            # HTML datetime-local format: 2026-04-19T14:30
            dt = datetime.strptime(remind_at_raw, "%Y-%m-%dT%H:%M")
            remind_at = dt.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            return "", None, None, "Ongeldige datum/tijd."
    return text, remind_at, tag, None


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Debug OFF by default. Enable only locally via FLASK_DEBUG=1.
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    create_app().run(host=host, port=port, debug=debug)
