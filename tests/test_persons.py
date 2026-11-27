from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.extensions import db
from app.models import Person
from app.services.faces import DetectedFace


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


def create_person(client, token, student_no="241250001"):
    return client.post(
        "/api/persons",
        data={
            "name": "张三",
            "student_no": student_no,
            "dept": "计算机",
            "photo": (BytesIO(make_jpeg()), "face.jpg"),
        },
        headers={"X-CSRF-Token": token},
        content_type="multipart/form-data",
    )


def test_persons_require_login(client):
    response = client.get("/api/persons")
    assert response.status_code == 401


def test_create_person(client, admin, fake_face, fake_storage):
    token = login(client)
    response = create_person(client, token)
    assert response.status_code == 201
    data = response.get_json()
    assert data["name"] == "张三"
    assert data["student_no"] == "241250001"
    assert data["image_url"].startswith("https://fake-obs.local/")

    person = db.session.execute(select(Person)).scalar_one()
    assert person.face_id in fake_face.faces
    assert person.image_key in fake_storage.objects


def test_create_person_requires_csrf(client, admin):
    login(client)
    response = create_person(client, "")
    assert response.status_code == 403


def test_create_person_duplicate_student_no(client, admin):
    token = login(client)
    assert create_person(client, token).status_code == 201
    response = create_person(client, token)
    assert response.status_code == 409
    assert response.get_json() == {"error": "student_no_exists"}


def test_create_person_invalid_image(client, admin):
    token = login(client)
    response = client.post(
        "/api/persons",
        data={
            "name": "张三",
            "student_no": "241250002",
            "photo": (BytesIO(b"not an image"), "face.jpg"),
        },
        headers={"X-CSRF-Token": token},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert response.get_json() == {"error": "invalid_photo"}


def test_create_person_without_face(client, admin, fake_face):
    token = login(client)
    fake_face.detect_result = []
    response = create_person(client, token)
    assert response.status_code == 400
    assert response.get_json() == {"error": "face_count"}


def test_create_person_with_multiple_faces(client, admin, fake_face):
    token = login(client)
    fake_face.detect_result = [
        DetectedFace(200, 200),
        DetectedFace(180, 180),
    ]
    response = create_person(client, token)
    assert response.status_code == 400
    assert response.get_json() == {"error": "face_count"}


def test_create_person_face_too_small(client, admin, fake_face):
    token = login(client)
    fake_face.detect_result = [DetectedFace(50, 200)]
    response = create_person(client, token)
    assert response.status_code == 400
    assert response.get_json() == {"error": "face_too_small"}


def test_list_persons(client, admin):
    token = login(client)
    assert create_person(client, token, "241250003").status_code == 201
    response = client.get("/api/persons?page=1&size=10")
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 1
    assert data["items"][0]["student_no"] == "241250003"


def test_delete_person(client, admin, fake_face, fake_storage):
    token = login(client)
    created = create_person(client, token, "241250004").get_json()
    person = db.session.get(Person, created["id"])

    response = client.delete(
        f"/api/persons/{created['id']}",
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 204
    assert db.session.get(Person, created["id"]) is None
    assert person.face_id in fake_face.deleted
    assert person.image_key not in fake_storage.objects


def test_delete_person_not_found(client, admin):
    token = login(client)
    response = client.delete(
        "/api/persons/999", headers={"X-CSRF-Token": token}
    )
    assert response.status_code == 404
