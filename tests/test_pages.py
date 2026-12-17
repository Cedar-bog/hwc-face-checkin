def test_home_links_to_registration_login_and_checkin(client):
    response = client.get("/")
    assert response.status_code == 200
    for path in (b"/account/register", b"/account/login", b"/checkin"):
        assert path in response.data


def test_checkin_page(client):
    response = client.get("/checkin")
    assert response.status_code == 200
    assert "人脸签到".encode() in response.data
    assert b"checkin.js" in response.data
    assert "拍照或选择照片".encode() in response.data
    assert b'id="photo-input" type="file" accept="image/*" hidden' in response.data
    assert b'take-photo' not in response.data
    assert b'capture=' not in response.data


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
