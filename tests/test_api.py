from fastapi.testclient import TestClient

from apps.api.main import app

client = TestClient(app)


def test_analyze_bundled_example():
    response = client.post("/analyze/openapi", json={"example": "minicommerce-v2"})
    assert response.status_code == 200
    body = response.json()
    assert body["api_name"] == "MiniCommerce V2"
    assert body["tool_analyses"]


def test_invalid_source_is_rejected():
    response = client.post("/analyze/openapi", json={})
    assert response.status_code == 422
