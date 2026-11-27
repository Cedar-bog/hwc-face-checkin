import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import select

from ..extensions import db
from ..models import Checkin, Person
from ..services import get_face_service, get_storage
from ..services.concurrency import get_frs_limiter
from ..services.faces import FaceError
from ..services.images import ImageError, normalize_image
from ..ratelimit import get_checkin_limiter
from ..services.storage import StorageError
from ..utils.time import CN_TZ, to_iso

bp = Blueprint("checkin", __name__, url_prefix="/api")


@bp.post("/checkin")
def checkin():
    rate_limiter = get_checkin_limiter()
    if not rate_limiter.allow(request.remote_addr or "unknown"):
        response = jsonify(error="too_many_requests")
        response.status_code = 429
        response.headers["Retry-After"] = str(
            current_app.config["CHECKIN_RATE_WINDOW"]
        )
        return response

    photo = request.files.get("photo")
    if photo is None:
        return jsonify(error="photo_required"), 400

    try:
        image = normalize_image(
            photo.read(),
            current_app.config["IMAGE_MAX_BYTES"],
            current_app.config["IMAGE_MAX_SIDE"],
        )
    except ImageError as exc:
        return jsonify(error=exc.code), 400

    face_service = get_face_service()
    limiter = get_frs_limiter()
    if not limiter.try_acquire():
        return _busy_response()

    try:
        faces = face_service.detect(image)
        if len(faces) != 1:
            return jsonify(error="face_count"), 400
        if min(faces[0].width, faces[0].height) < current_app.config[
            "IMAGE_MIN_FACE_SIDE"
        ]:
            return jsonify(error="face_too_small"), 400

        hit = face_service.search(
            image, current_app.config["FRS_SIMILARITY_THRESHOLD"]
        )
    except FaceError as exc:
        return _recognition_error(exc)
    finally:
        limiter.release()

    if hit is None or not hit.external_image_id:
        return jsonify(result="not_found"), 200
    if hit.similarity < current_app.config["FRS_SIMILARITY_THRESHOLD"]:
        return jsonify(result="not_found"), 200

    person = db.session.execute(
        select(Person)
        .where(Person.face_uuid == hit.external_image_id)
        .with_for_update()
    ).scalar_one_or_none()
    if person is None:
        db.session.rollback()
        return jsonify(result="not_found"), 200

    existing = _recent_checkin(person.id)
    if existing is not None:
        db.session.commit()
        return _ok_response(person.name, existing)

    image_key = _checkin_image_key()
    storage = get_storage()
    try:
        storage.put(image_key, image, "image/jpeg")
    except StorageError as exc:
        db.session.rollback()
        current_app.logger.warning("obs put failed: %s", exc.detail)
        return jsonify(error="storage_unavailable"), 503

    record = Checkin(
        person_id=person.id,
        similarity=Decimal(str(round(hit.similarity, 3))),
        image_key=image_key,
    )
    db.session.add(record)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        _safe_delete_object(storage, image_key)
        current_app.logger.exception("create checkin failed")
        return jsonify(error="internal_error"), 500

    return _ok_response(person.name, record)


def _recent_checkin(person_id: int) -> Checkin | None:
    seconds = current_app.config["CHECKIN_IDEMPOTENCY_SECONDS"]
    if seconds <= 0:
        return None
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(
        seconds=seconds
    )
    return db.session.execute(
        select(Checkin)
        .where(Checkin.person_id == person_id, Checkin.created_at >= since)
        .order_by(Checkin.created_at.desc(), Checkin.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def _ok_response(name: str, record: Checkin):
    return jsonify(
        result="ok",
        name=name,
        similarity=float(record.similarity),
        time=to_iso(record.created_at),
    )


def _busy_response():
    response = jsonify(error="recognition_busy")
    response.status_code = 503
    response.headers["Retry-After"] = "2"
    return response


def _recognition_error(exc: FaceError):
    if exc.code in {"invalid_photo", "not_found"}:
        return jsonify(error="invalid_photo"), 400
    current_app.logger.warning("face service error: %s", exc.detail)
    return _busy_response()


def _checkin_image_key() -> str:
    now = datetime.now(CN_TZ)
    return f"checkins/{now:%Y/%m/%d}/{uuid.uuid4()}.jpg"


def _safe_delete_object(storage, image_key: str) -> None:
    try:
        storage.delete(image_key)
    except Exception:
        current_app.logger.exception("failed to delete OBS object %s", image_key)
