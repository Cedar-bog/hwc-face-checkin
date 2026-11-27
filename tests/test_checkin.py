from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.extensions import db
from app.models import Checkin, Person
from app.services.concurrency import get_frs_limiter
from app.services.faces import DetectedFace, FaceError, SearchHit


def make_jpeg(size=(300, 300)) -> bytes:
    image = Image.new("RGB", size, (180, 160, 140))
    output = BytesIO()
    image.save(output, format="JPEG")
    return output.getvalue()


def login(client) -> str:
    response = client.post(
        "/api/login", json={"username": "admin", "password": "secret"}
    )
    assert response.status_code == 200
    return response.get_json()["csrf_token"]


def create_person_record(client):
    token = login(client)
    response = client.post(
        "/api/persons",
        data={
            "name": "张三",
            "student_no": "241250010",
            "dept": "计算机",
            "photo": (BytesIO(make_jpeg()), "face.jpg"),
        },
        headers={"X-CSRF-Token": token},
        content_type="multipart/form-data",
    )
    assert response.status_code == 201
    return db.session.get(Person, response.get_json()["id"])


def post_checkin(client, photo=None):
    return client.post(
        "/api/checkin",
        data={
            "photo": (BytesIO(photo if photo is not None else make_jpeg()), "checkin.jpg")
        },
        content_type="multipart/form-data",
    )


def test_checkin_success(client, admin, fake_face, fake_storage):
    person = create_person_record(client)
    fake_face.search_result = SearchHit(
        face_id=person.face_id,
        external_image_id=person.face_uuid,
        similarity=0.962,
    )

    response = post_checkin(client)
    assert response.status_code == 200
    data = response.get_json()
    assert data["result"] == "ok"
    assert data["name"] == "张三"
    assert data["similarity"] == 0.962
    assert data["time"].endswith("+08:00")

    record = db.session.execute(select(Checkin)).scalar_one()
    assert record.person_id == person.id
    assert record.image_key.startswith("checkins/")
    assert record.image_key in fake_storage.objects


def test_checkin_not_found(client, admin):
    create_person_record(client)
    response = post_checkin(client)
    assert response.status_code == 200
    assert response.get_json() == {"result": "not_found"}
    assert db.session.execute(select(Checkin)).scalar_one_or_none() is None


def test_checkin_below_threshold(client, admin, fake_face):
    person = create_person_record(client)
    fake_face.search_result = SearchHit(
        face_id=person.face_id,
        external_image_id=person.face_uuid,
        similarity=0.5,
    )
    response = post_checkin(client)
    assert response.status_code == 200
    assert response.get_json() == {"result": "not_found"}


def test_checkin_unknown_person(client, admin, fake_face):
    person = create_person_record(client)
    fake_face.search_result = SearchHit(
        face_id=person.face_id,
        external_image_id="no-such-person",
        similarity=0.96,
    )
    response = post_checkin(client)
    assert response.status_code == 200
    assert response.get_json() == {"result": "not_found"}


def test_checkin_is_idempotent(client, admin, fake_face, fake_storage):
    person = create_person_record(client)
    fake_face.search_result = SearchHit(
        face_id=person.face_id,
        external_image_id=person.face_uuid,
        similarity=0.96,
    )

    first = post_checkin(client)
    second = post_checkin(client)
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.get_json()["result"] == "ok"

    records = db.session.execute(select(Checkin)).scalars().all()
    assert len(records) == 1
    checkin_objects = [
        key for key in fake_storage.objects if key.startswith("checkins/")
    ]
    assert len(checkin_objects) == 1


def test_checkin_multiple_faces(client, admin, fake_face):
    create_person_record(client)
    fake_face.detect_result = [
        DetectedFace(200, 200),
        DetectedFace(180, 180),
    ]
    response = post_checkin(client)
    assert response.status_code == 400
    assert response.get_json() == {"error": "face_count"}


def test_checkin_no_face(client, admin, fake_face):
    create_person_record(client)
    fake_face.detect_result = []
    response = post_checkin(client)
    assert response.status_code == 400
    assert response.get_json() == {"error": "face_count"}


def test_checkin_face_too_small(client, admin, fake_face):
    create_person_record(client)
    fake_face.detect_result = [DetectedFace(50, 200)]
    response = post_checkin(client)
    assert response.status_code == 400
    assert response.get_json() == {"error": "face_too_small"}


def test_checkin_invalid_image(client, admin):
    response = post_checkin(client, b"not an image")
    assert response.status_code == 400
    assert response.get_json() == {"error": "invalid_photo"}


def test_checkin_missing_photo(client, admin):
    response = client.post("/api/checkin", data={})
    assert response.status_code == 400
    assert response.get_json() == {"error": "photo_required"}


def test_checkin_rate_limited(client, admin, fake_face):
    create_person_record(client)
    fake_face.detect_error = FaceError("rate_limited")
    response = post_checkin(client)
    assert response.status_code == 503
    assert response.headers["Retry-After"] == "2"


def test_checkin_service_unavailable(client, admin, fake_face):
    person = create_person_record(client)
    fake_face.search_result = SearchHit(
        face_id=person.face_id,
        external_image_id=person.face_uuid,
        similarity=0.96,
    )
    fake_face.search_error = FaceError("service_unavailable")
    response = post_checkin(client)
    assert response.status_code == 503


def test_checkin_busy(client, admin):
    create_person_record(client)
    limiter = get_frs_limiter()
    assert limiter.try_acquire()
    try:
        response = post_checkin(client)
        assert response.status_code == 503
        assert response.headers["Retry-After"] == "2"
    finally:
        limiter.release()
