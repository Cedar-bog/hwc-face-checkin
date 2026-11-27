def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "ok"}


def test_unknown_api_returns_json(client):
    response = client.get("/api/unknown")
    assert response.status_code == 404
    assert response.get_json() == {"error": "not_found"}
