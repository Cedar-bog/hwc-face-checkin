import secrets
from functools import wraps

import bcrypt
from flask import (
    Blueprint,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import select

from .extensions import db
from .models import Admin
from .ratelimit import login_limiter

bp = Blueprint("auth", __name__)

ADMIN_API_PREFIXES = ("/api/persons", "/api/checkins")
PROTECTED_WRITE_PREFIXES = ("/api/persons", "/api/checkins", "/api/logout")


def current_admin() -> Admin | None:
    admin_id = session.get("admin_id")
    if not admin_id:
        return None
    admin = db.session.get(Admin, admin_id)
    if admin is None:
        session.clear()
    return admin


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_admin() is None:
            if request.path.startswith("/api/"):
                return jsonify(error="unauthorized"), 401
            return redirect(url_for("auth.login_page"))
        return view(*args, **kwargs)

    return wrapped


def csrf_protect(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not _csrf_valid():
            return jsonify(error="csrf_failed"), 403
        return view(*args, **kwargs)

    return wrapped


def _csrf_valid() -> bool:
    token = request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf_token", "")
    if not token or not expected:
        return False
    return secrets.compare_digest(token, expected)


def _under(path: str, prefixes: tuple[str, ...]) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in prefixes)


@bp.before_app_request
def protect_admin_api():
    if not _under(request.path, ADMIN_API_PREFIXES):
        return None
    if current_admin() is None:
        return jsonify(error="unauthorized"), 401
    return None


@bp.before_app_request
def protect_admin_writes():
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return None
    if not _under(request.path, PROTECTED_WRITE_PREFIXES):
        return None
    if current_admin() is None:
        return jsonify(error="unauthorized"), 401
    if not _csrf_valid():
        return jsonify(error="csrf_failed"), 403
    return None


@bp.get("/login")
def login_page():
    if current_admin() is not None:
        return redirect(url_for("auth.admin_page"))
    return render_template("login.html")


@bp.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    ip = request.remote_addr or ""

    if (
            not username
            or not password
            or len(username) > 32
            or len(password.encode("utf-8")) > 72
    ):
        login_limiter.record_failure(ip, username[:32])
        return jsonify(error="invalid_credentials"), 401
    if not login_limiter.allow(ip, username):
        return jsonify(error="too_many_attempts"), 429

    admin = db.session.execute(
        select(Admin).where(Admin.username == username)
    ).scalar_one_or_none()

    if admin is None or not bcrypt.checkpw(
            password.encode("utf-8"), admin.password_hash.encode("utf-8")
    ):
        login_limiter.record_failure(ip, username)
        return jsonify(error="invalid_credentials"), 401

    login_limiter.reset(ip, username)
    session.clear()
    session.permanent = True
    session["admin_id"] = admin.id
    session["username"] = admin.username
    session["csrf_token"] = secrets.token_urlsafe(32)
    return jsonify(username=admin.username, csrf_token=session["csrf_token"])


@bp.post("/api/logout")
@login_required
@csrf_protect
def logout():
    session.clear()
    return "", 204


@bp.get("/admin")
@login_required
def admin_page():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return render_template(
        "admin.html",
        username=session.get("username", ""),
        csrf_token=token,
    )
