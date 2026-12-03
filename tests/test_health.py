from fastapi.testclient import TestClient

from app.main import create_app
from conftest import FakeConversaRepository


client = TestClient(create_app(repositorio=FakeConversaRepository()))


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_swagger_ui_is_available():
    response = client.get("/docs")

    assert response.status_code == 200
