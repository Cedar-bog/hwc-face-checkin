import re
from datetime import datetime
from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.extensions import db
from app.models import Checkin, ParticipantAccount, Person
from app.services.faces import SearchHit


def photo():
    stream = BytesIO()
    Image.new("RGB", (300, 300), (180, 160, 140)).save(stream, format="JPEG")
    stream.seek(0)
    return stream, "face.jpg"


def form_token(response):
    return re.search(rb'name="form_token" value="([^"]+)"', response.data)[1].decode()


def register(client, student_no="DEMO001"):
    token = form_token(client.get("/account/register"))
    return client.post("/account/register", data={
        "form_token": token, "student_no": student_no, "name": "演示甲",
        "password": "example-123", "dept": "云计算", "photo": photo(),
    })


def test_participant_registration_checkin_and_logout(app, client, admin, fake_face):
    assert client.get("/account").location == "/account/login"
    response = register(client)
    assert response.status_code == 303
    login_page = client.get(response.location)
    assert "注册成功".encode() in login_page.data

    person = db.session.execute(select(Person)).scalar_one()
    assert person.account.password_hash != "example-123"
    response = client.post("/account/login", data={
        "form_token": form_token(login_page), "student_no": "DEMO001",
        "password": "example-123",
    })
    assert response.status_code == 303
    assert client.get("/api/persons").status_code == 401
    assert client.get("/admin").location == "/login"

    visitor = app.test_client()
    assert visitor.get("/checkin").status_code == 200
    fake_face.search_result = SearchHit(person.face_id, person.face_uuid, 0.97)
    signed_in = visitor.post("/api/checkin", data={"photo": photo()}).get_json()
    assert signed_in["name"] == "演示甲"
    fake_face.search_result = None
    unknown = visitor.post("/api/checkin", data={"photo": photo()}).get_json()
    assert unknown == {"result": "not_found"}
    record = db.session.execute(select(Checkin)).scalar_one()
    assert record.person_id == person.id

    other = Person(
        name="演示乙", student_no="DEMO002", face_id="face-other",
        image_key="persons/other.jpg",
    )
    db.session.add(Checkin(
        person=other, similarity=0.95, image_key="checkins/other.jpg",
        created_at=datetime(2000, 1, 1),
    ))
    db.session.commit()

    history = client.get(f"/account?person_id={other.id}")
    assert "演示甲".encode() in history.data
    assert signed_in["time"][:10].encode() in history.data
    assert b"2000-01-01" not in history.data
    assert client.post("/account/logout").status_code == 403
    assert client.post(
        "/account/logout", data={"form_token": form_token(history)}
    ).location == "/"
    assert client.get("/account").location == "/account/login"
    assert db.session.get(ParticipantAccount, person.id) is not None
    assert db.session.get(Checkin, record.id) is not None

    operator = app.test_client()
    assert operator.post("/api/login", json={"username": "admin", "password": "secret"}).status_code == 200
    assert {p["student_no"] for p in operator.get("/api/persons").get_json()["items"]} == {
        "DEMO001", "DEMO002",
    }


def test_existing_student_number_cannot_be_claimed(client):
    original = Person(
        name="管理员代录", student_no="DEMO001", face_id="face-existing",
        image_key="persons/existing.jpg",
    )
    db.session.add(original)
    db.session.commit()

    assert register(client).status_code == 409
    assert original.account is None
    assert db.session.execute(select(Person)).scalar_one().id == original.id


def test_failed_face_validation_does_not_create_account(client, fake_face):
    fake_face.detect_result = []
    assert register(client).status_code == 400
    assert db.session.execute(select(Person)).scalar_one_or_none() is None
    assert db.session.execute(select(ParticipantAccount)).scalar_one_or_none() is None
