import secrets

import bcrypt
from flask import (
    Blueprint, abort, make_response, redirect, render_template, request, session, url_for,
)
from sqlalchemy import select

from .api.persons import enroll_person
from .extensions import db
from .models import Checkin, ParticipantAccount, Person
from .ratelimit import LoginLimiter, SlidingWindowLimiter
from .utils.time import to_iso

bp = Blueprint("pages", __name__)
participant_login_limiter = LoginLimiter()
registration_limiter = SlidingWindowLimiter(10, 60)

ENROLLMENT_ERRORS = {
    "invalid_name": "请输入有效的姓名。",
    "invalid_student_no": "请输入有效的学号。",
    "invalid_dept": "班级或部门名称太长。",
    "student_no_exists": "该学号已录入。已有账号请登录，否则请联系管理员。",
    "photo_required": "请选择标准人脸照。",
    "invalid_photo": "照片格式不支持或已损坏。",
    "photo_too_large": "照片太大，请选择较小的照片。",
    "face_count": "标准照需要恰好一张人脸。",
    "face_too_small": "人脸太小，请换一张清晰的近照。",
}


@bp.get("/")
def home():
    return render_template("home.html", person=_current_participant())


@bp.get("/checkin")
def checkin_page():
    return render_template("checkin.html")


@bp.route("/account/register", methods=["GET", "POST"])
def register():
    if _current_participant() is not None:
        return redirect(url_for("pages.my_checkins"))
    if request.method == "GET":
        return _account_form(registering=True)

    _require_form_token()
    if not registration_limiter.allow(request.remote_addr or ""):
        return _account_form(
            registering=True, error="注册请求过多，请稍后重试。", status=429
        )

    password = request.form.get("password", "")
    if len(password) < 8 or len(password.encode("utf-8")) > 72:
        return _account_form(
            registering=True, error="密码至少需要 8 个字符，且不能超过 72 字节。",
            status=400,
        )

    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode()
    response = make_response(enroll_person(password_hash=password_hash))
    if response.status_code == 201:
        return redirect(url_for("pages.participant_login", registered=1), code=303)
    error = ENROLLMENT_ERRORS.get(
        response.get_json()["error"], "暂时无法完成注册，请稍后重试。"
    )
    return _account_form(registering=True, error=error, status=response.status_code)


@bp.route("/account/login", methods=["GET", "POST"])
def participant_login():
    if _current_participant() is not None:
        return redirect(url_for("pages.my_checkins"))
    if request.method == "GET":
        return _account_form()

    _require_form_token()
    student_no = request.form.get("student_no", "").strip()
    password = request.form.get("password", "").encode("utf-8")
    if not student_no or len(student_no) > 32 or not password or len(password) > 72:
        return _account_form(error="学号或密码错误。", status=401)

    ip = request.remote_addr or ""
    if not participant_login_limiter.allow(ip, student_no):
        return _account_form(error="登录尝试过多，请稍后重试。", status=429)
    account = db.session.execute(
        select(ParticipantAccount).join(ParticipantAccount.person)
        .where(Person.student_no == student_no)
    ).scalar_one_or_none()
    if account is None or not bcrypt.checkpw(password, account.password_hash.encode()):
        participant_login_limiter.record_failure(ip, student_no)
        return _account_form(error="学号或密码错误。", status=401)

    participant_login_limiter.reset(ip, student_no)
    session.clear()
    session.permanent = True
    session["participant_id"] = account.person_id
    return redirect(url_for("pages.my_checkins"), code=303)


@bp.get("/account")
def my_checkins():
    person = _current_participant()
    if person is None:
        return redirect(url_for("pages.participant_login"))
    records = db.paginate(
        select(Checkin).where(Checkin.person_id == person.id)
        .order_by(Checkin.created_at.desc(), Checkin.id.desc()),
        per_page=20,
        error_out=False,
    )
    return render_template(
        "my_checkins.html", person=person, records=records, to_iso=to_iso,
        form_token=_form_token(),
    )


@bp.post("/account/logout")
def participant_logout():
    _require_form_token()
    session.pop("participant_id", None)
    session.pop("participant_form_token", None)
    return redirect(url_for("pages.home"), code=303)


def _current_participant() -> Person | None:
    person_id = session.get("participant_id")
    if person_id is None:
        return None
    account = db.session.get(ParticipantAccount, person_id)
    if account is None:
        session.pop("participant_id", None)
        return None
    return account.person


def _account_form(*, registering=False, error="", status=200):
    return render_template(
        "participant_form.html", registering=registering, error=error,
        form_token=_form_token(),
    ), status


def _form_token() -> str:
    token = session.get("participant_form_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["participant_form_token"] = token
    return token


def _require_form_token() -> None:
    expected = session.get("participant_form_token", "")
    submitted = request.form.get("form_token", "")
    if not expected or not secrets.compare_digest(submitted.encode(), expected.encode()):
        abort(403)
