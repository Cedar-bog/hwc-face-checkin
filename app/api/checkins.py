from flask import Blueprint, jsonify, request
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..extensions import db
from ..models import Checkin
from ..services import get_storage
from ..utils.time import local_date_range, to_iso

bp = Blueprint("checkins", __name__, url_prefix="/api")


def _int_arg(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = request.args.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return min(max(value, minimum), maximum)


@bp.get("/checkins")
def list_checkins():
    page = _int_arg("page", 1, 1, 1_000_000)
    size = _int_arg("size", 20, 1, 100)

    statement = (
        select(Checkin)
        .options(selectinload(Checkin.person))
        .order_by(Checkin.created_at.desc(), Checkin.id.desc())
    )

    date_value = (request.args.get("date") or "").strip()
    if date_value:
        try:
            start, end = local_date_range(date_value)
        except ValueError:
            return jsonify(error="invalid_date"), 400
        statement = statement.where(
            Checkin.created_at >= start, Checkin.created_at < end
        )

    pagination = db.paginate(
        statement,
        page=page,
        per_page=size,
        error_out=False,
    )
    storage = get_storage()
    return jsonify(
        items=[_checkin_dict(record, storage) for record in pagination.items],
        page=page,
        size=size,
        total=pagination.total,
        pages=pagination.pages,
    )


def _checkin_dict(record: Checkin, storage) -> dict:
    try:
        image_url = storage.presign(record.image_key)
    except Exception:
        image_url = None
    person = record.person
    return {
        "id": record.id,
        "person_id": record.person_id,
        "name": person.name if person else "",
        "student_no": person.student_no if person else "",
        "similarity": float(record.similarity),
        "image_url": image_url,
        "created_at": to_iso(record.created_at),
    }
