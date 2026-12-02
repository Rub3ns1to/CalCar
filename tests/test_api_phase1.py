"""Tests de integración básicos de FastAPI en Fase 1."""

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app


def _build_test_client() -> TestClient:
    test_app = create_app()
    test_app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None)
    return TestClient(test_app)


def test_root_endpoint() -> None:
    client = _build_test_client()
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["app_name"] == "AutoJusto"
    assert payload["health_url"] == "/api/v1/health"


def test_health_endpoint() -> None:
    client = _build_test_client()
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["model_ready"] is False
    assert payload["byok_required"] is True
    assert payload["server_ai_enabled"] is False
    assert payload["max_photos"] == 20
    assert payload["default_openrouter_model"] == "google/gemini-2.5-flash"


def test_dgt_label_endpoint_valid_cases() -> None:
    client = _build_test_client()

    res_gasolina = client.get("/api/v1/dgt-label", params={"year": 2019, "fuel": "Gasolina"})
    assert res_gasolina.status_code == 200
    assert res_gasolina.json()["dgt_label"] == "C"

    res_diesel = client.get("/api/v1/dgt-label", params={"year": 2011, "fuel": "diesel"})
    assert res_diesel.status_code == 200
    data_diesel = res_diesel.json()
    assert data_diesel["fuel"] == "Diésel"
    assert data_diesel["dgt_label"] == "B"


def test_dgt_label_endpoint_invalid_fuel() -> None:
    client = _build_test_client()
    response = client.get("/api/v1/dgt-label", params={"year": 2019, "fuel": "Nuclear"})
    assert response.status_code == 422
