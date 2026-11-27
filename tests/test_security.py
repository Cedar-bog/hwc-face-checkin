from io import BytesIO

from PIL import Image


def make_jpeg(size=(300, 300)) -> bytes:
    image = Image.new("RGB", size, (180, 160, 140))
    output = BytesIO()
    image.save(output, format="JPEG")
    return output.getvalue()


def post_checkin(client):
    return client.post(
        "/api/checkin",
        data={"photo": (BytesIO(make_jpeg()), "checkin.jpg")},
        content_type="multipart/form-data",
    )


def test_security_headers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "same-origin"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_api_responses_are_not_cached(client):
    response = client.get("/api/unknown")
    assert response.status_code == 404
    assert response.headers["Cache-Control"] == "no-store"


def test_login_rejects_oversized_password(client, admin):
    response = client.post(
        "/api/login",
        json={"username": "admin", "password": "x" * 100},
    )
    assert response.status_code == 401


def test_checkin_rate_limit(client, admin):
    assert post_checkin(client).status_code == 200
    assert post_checkin(client).status_code == 200

    response = post_checkin(client)
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"
    assert response.get_json() == {"error": "too_many_requests"}
