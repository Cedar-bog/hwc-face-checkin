def test_checkin_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "人脸签到".encode() in response.data
    assert b"checkin.js" in response.data


def test_admin_page_requires_login(client):
    response = client.get("/admin")
    assert response.status_code == 302


def test_admin_page_renders_after_login(client, admin):
    client.post("/api/login", json={"username": "admin", "password": "secret"})
    response = client.get("/admin")
    assert response.status_code == 200
    assert "人员库".encode() in response.data
    assert "签到记录".encode() in response.data
    assert b"admin.js" in response.data
    assert b'name="csrf-token"' in response.data
    assert b"window.CSRF_TOKEN" not in response.data
