import uuid

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import ParticipantAccount, Person
from ..services import get_face_service, get_storage
from ..services.faces import FaceError
from ..services.images import ImageError, normalize_image
from ..services.storage import StorageError
from .serializers import person_dict

bp = Blueprint("persons", __name__, url_prefix="/api")


def _int_arg(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = request.args.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return min(max(value, minimum), maximum)


@bp.get("/persons")
def list_persons():
    page = _int_arg("page", 1, 1, 1_000_000)
    size = _int_arg("size", 20, 1, 100)
    pagination = db.paginate(
        select(Person).order_by(Person.created_at.desc(), Person.id.desc()),
        page=page,
        per_page=size,
        error_out=False,
    )
    storage = get_storage()
    return jsonify(
        items=[person_dict(person, storage) for person in pagination.items],
        page=page,
        size=size,
        total=pagination.total,
        pages=pagination.pages,
    )


@bp.post("/persons")
def create_person():
    return enroll_person()


def enroll_person(password_hash: str | None = None):
    name = (request.form.get("name") or "").strip()
    student_no = (request.form.get("student_no") or "").strip()
    dept = (request.form.get("dept") or "").strip() or None

    if not name or len(name) > 32:
        return jsonify(error="invalid_name"), 400
    if not student_no or len(student_no) > 32:
        return jsonify(error="invalid_student_no"), 400
    if dept is not None and len(dept) > 64:
        return jsonify(error="invalid_dept"), 400

    existing = db.session.execute(
        select(Person.id).where(Person.student_no == student_no)
    ).scalar_one_or_none()
    if existing is not None:
        return jsonify(error="student_no_exists"), 409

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
    try:
        faces = face_service.detect(image)
    except FaceError as exc:
        return _face_error_response(exc)

    if len(faces) != 1:
        return jsonify(error="face_count"), 400
    if min(faces[0].width, faces[0].height) < current_app.config["IMAGE_MIN_FACE_SIDE"]:
        return jsonify(error="face_too_small"), 400

    face_uuid = str(uuid.uuid4())
    image_key = f"persons/{face_uuid}.jpg"
    storage = get_storage()

    try:
        storage.put(image_key, image, "image/jpeg")
    except StorageError as exc:
        current_app.logger.warning("obs put failed: %s", exc.detail)
        return jsonify(error="storage_unavailable"), 503

    try:
        face_id = face_service.add_face(image, face_uuid)
    except FaceError as exc:
        _safe_delete_object(storage, image_key)
        return _face_error_response(exc)

    person = Person(
        name=name,
        student_no=student_no,
        dept=dept,
        face_uuid=face_uuid,
        face_id=face_id,
        image_key=image_key,
    )
    if password_hash is not None:
        person.account = ParticipantAccount(password_hash=password_hash)
    db.session.add(person)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        _safe_delete_face(face_service, face_id)
        _safe_delete_object(storage, image_key)
        return jsonify(error="student_no_exists"), 409
    except Exception:
        db.session.rollback()
        _safe_delete_face(face_service, face_id)
        _safe_delete_object(storage, image_key)
        current_app.logger.exception("create person failed")
        return jsonify(error="internal_error"), 500

    if password_hash is not None:
        return jsonify(student_no=person.student_no), 201
    return jsonify(person_dict(person, storage)), 201


@bp.delete("/persons/<int:person_id>")
def delete_person(person_id: int):
    person = db.session.get(Person, person_id)
    if person is None:
        return jsonify(error="not_found"), 404

    face_id = person.face_id
    image_key = person.image_key
    try:
        db.session.delete(person)
        db.session.commit()
    except Exception:
        db.session.rollback()
        current_app.logger.exception("delete person failed")
        return jsonify(error="internal_error"), 500

    _safe_delete_face(get_face_service(), face_id)
    _safe_delete_object(get_storage(), image_key)
    return "", 204


def _face_error_response(exc: FaceError):
    if exc.code == "rate_limited":
        response = jsonify(error="recognition_busy")
        response.status_code = 503
        response.headers["Retry-After"] = "2"
        return response
    if exc.code in {"invalid_photo", "not_found"}:
        return jsonify(error="invalid_photo"), 400
    current_app.logger.warning("face service error: %s", exc.detail)
    return jsonify(error="recognition_unavailable"), 503


def _safe_delete_face(face_service, face_id: str) -> None:
    try:
        face_service.delete_face(face_id)
    except Exception:
        current_app.logger.exception("failed to delete FRS face %s", face_id)


def _safe_delete_object(storage, image_key: str) -> None:
    try:
        storage.delete(image_key)
    except Exception:
        current_app.logger.exception("failed to delete OBS object %s", image_key)
