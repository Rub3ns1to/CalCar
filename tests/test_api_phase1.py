"""Tests de integración básicos de FastAPI en Fase 1."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app


def _build_test_client(model_path: Path | None = None) -> TestClient:
    test_app = create_app()
    custom_settings = Settings(
        _env_file=None,
        model_path=model_path or Path("models/car_price_pipeline.joblib"),
    )
    test_app.dependency_overrides[get_settings] = lambda: custom_settings
    return TestClient(test_app)


def test_root_endpoint() -> None:
    client = _build_test_client()
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["app_name"] == "CalCar"
    assert payload["health_url"] == "/api/v1/health"


def test_health_endpoint(tmp_path: Path) -> None:
    missing_model = tmp_path / "missing.joblib"
    client_missing = _build_test_client(model_path=missing_model)
    res_missing = client_missing.get("/api/v1/health")
    assert res_missing.status_code == 200
    payload_missing = res_missing.json()
    assert payload_missing["status"] == "ok"
    assert payload_missing["app_name"] == "CalCar"
    assert payload_missing["model_ready"] is False
    assert payload_missing["external_api_required"] is False

    existing_model = tmp_path / "ready.joblib"
    existing_model.write_bytes(b"stub")
    client_ready = _build_test_client(model_path=existing_model)
    res_ready = client_ready.get("/api/v1/health")
    assert res_ready.status_code == 200
    assert res_ready.json()["model_ready"] is True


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
