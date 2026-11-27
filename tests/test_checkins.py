from datetime import datetime, timedelta
from io import BytesIO

from PIL import Image

from app.extensions import db
from app.models import Person
from app.services.faces import SearchHit
from app.utils.time import CN_TZ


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


def create_person_record(client, student_no="241250020"):
    token = login(client)
    response = client.post(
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
    assert response.status_code == 201
    return db.session.get(Person, response.get_json()["id"])


def post_checkin(client):
    return client.post(
        "/api/checkin",
        data={"photo": (BytesIO(make_jpeg()), "checkin.jpg")},
        content_type="multipart/form-data",
    )


def test_checkins_require_login(client):
    response = client.get("/api/checkins")
    assert response.status_code == 401


def test_list_checkins(client, admin, fake_face):
    person = create_person_record(client)
    fake_face.search_result = SearchHit(
        face_id=person.face_id,
        external_image_id=person.face_uuid,
        similarity=0.96,
    )
    assert post_checkin(client).status_code == 200

    response = client.get("/api/checkins?page=1&size=10")
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 1
    item = data["items"][0]
    assert item["name"] == "张三"
    assert item["student_no"] == "241250020"
    assert item["similarity"] == 0.96
    assert item["image_url"].startswith("https://fake-obs.local/")
    assert item["created_at"].endswith("+08:00")


def test_filter_checkins_by_local_date(client, admin, fake_face):
    person = create_person_record(client)
    fake_face.search_result = SearchHit(
        face_id=person.face_id,
        external_image_id=person.face_uuid,
        similarity=0.96,
    )
    assert post_checkin(client).status_code == 200

    today = datetime.now(CN_TZ).date().isoformat()
    yesterday = (datetime.now(CN_TZ).date() - timedelta(days=1)).isoformat()

    response = client.get(f"/api/checkins?date={today}")
    assert response.status_code == 200
    assert response.get_json()["total"] == 1

    response = client.get(f"/api/checkins?date={yesterday}")
    assert response.status_code == 200
    assert response.get_json()["total"] == 0


def test_invalid_date(client, admin):
    login(client)
    response = client.get("/api/checkins?date=2026-13-40")
    assert response.status_code == 400
    assert response.get_json() == {"error": "invalid_date"}


def test_checkins_pagination(client, admin, fake_face):
    first = create_person_record(client, "241250021")
    fake_face.search_result = SearchHit(
        face_id=first.face_id,
        external_image_id=first.face_uuid,
        similarity=0.96,
    )
    assert post_checkin(client).status_code == 200

    second = create_person_record(client, "241250022")
    fake_face.search_result = SearchHit(
        face_id=second.face_id,
        external_image_id=second.face_uuid,
        similarity=0.95,
    )
    assert post_checkin(client).status_code == 200

    page_one = client.get("/api/checkins?page=1&size=1").get_json()
    page_two = client.get("/api/checkins?page=2&size=1").get_json()
    assert page_one["total"] == 2
    assert page_one["pages"] == 2
    assert len(page_one["items"]) == 1
    assert len(page_two["items"]) == 1
    assert page_one["items"][0]["id"] != page_two["items"][0]["id"]
