def test_login_success(client, admin):
    response = client.post(
        "/api/login", json={"username": "admin", "password": "secret"}
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["username"] == "admin"
    assert data["csrf_token"]


def test_login_wrong_password(client, admin):
    response = client.post(
        "/api/login", json={"username": "admin", "password": "wrong"}
    )
    assert response.status_code == 401
    assert response.get_json() == {"error": "invalid_credentials"}


def test_login_unknown_user(client, admin):
    response = client.post(
        "/api/login", json={"username": "nobody", "password": "secret"}
    )
    assert response.status_code == 401


def test_admin_page_requires_login(client):
    response = client.get("/admin")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_admin_page_after_login(client, admin):
    client.post("/api/login", json={"username": "admin", "password": "secret"})
    response = client.get("/admin")
    assert response.status_code == 200
    assert b"admin" in response.data


def test_logout_with_csrf(client, admin):
    login = client.post(
        "/api/login", json={"username": "admin", "password": "secret"}
    )
    token = login.get_json()["csrf_token"]
    response = client.post("/api/logout", headers={"X-CSRF-Token": token})
    assert response.status_code == 204
    assert client.get("/admin").status_code == 302


def test_logout_without_csrf(client, admin):
    client.post("/api/login", json={"username": "admin", "password": "secret"})
    response = client.post("/api/logout")
    assert response.status_code == 403


def test_login_rate_limit(client, admin):
    for _ in range(5):
        response = client.post(
            "/api/login", json={"username": "admin", "password": "bad"}
        )
        assert response.status_code == 401

    response = client.post(
        "/api/login", json={"username": "admin", "password": "bad"}
    )
    assert response.status_code == 429
