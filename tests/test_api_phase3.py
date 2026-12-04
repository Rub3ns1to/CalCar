"""Tests de integración de los endpoints FastAPI en Fase 3."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app
from ml.train import train_and_save


@pytest.fixture(scope="module")
def api_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    tmp_dir: Path = tmp_path_factory.mktemp("phase3_api")
    model_path = tmp_dir / "car_price_pipeline.joblib"
    metrics_path = tmp_dir / "metrics.json"
    train_and_save(
        output_model=model_path,
        output_metrics=metrics_path,
        synthetic_samples=1000,
        seed=99,
        force_synthetic=True,
    )

    test_app = create_app()
    custom_settings = Settings(_env_file=None, model_path=model_path, metrics_path=metrics_path)
    test_app.dependency_overrides[get_settings] = lambda: custom_settings
    return TestClient(test_app)


def test_catalog_and_model_info_endpoints(api_client: TestClient) -> None:
    res_cat = api_client.get("/api/v1/catalog")
    assert res_cat.status_code == 200
    cat = res_cat.json()
    assert len(cat["makes"]) > 5
    assert len(cat["provinces"]) >= 10
    assert len(cat["sample_cars"]) == 3

    res_info = api_client.get("/api/v1/model-info")
    assert res_info.status_code == 200
    info = res_info.json()
    assert info["model_type"] == "LGBMRegressor"
    assert info["shap_ready"] is True
    assert info["metrics"]["r2"] > 0.75
    assert info["metrics"]["mae_eur"] > 0


def test_valuate_endpoint_auto_and_manual_dgt_and_unknown_car(api_client: TestClient) -> None:
    payload_auto = {
        "make": "SEAT",
        "model": "León",
        "year": 2020,
        "km": 68000,
        "fuel": "Gasolina",
        "transmission": "Manual",
        "power_cv": 130,
        "province": "Madrid",
        "condition": "Bueno",
        "checklist": {"bodywork_clean": True, "maintenance_up_to_date": True},
    }
    res_auto = api_client.post("/api/v1/valuate", json=payload_auto)
    assert res_auto.status_code == 200
    data_auto = res_auto.json()
    assert data_auto["vehicle"]["dgt_auto_computed"] is True
    assert data_auto["vehicle"]["dgt_label"] == "C"
    assert len(data_auto["factors"]) == 7
    assert len(data_auto["depreciation_3y"]) == 4

    # Etiqueta DGT editada manualmente por el usuario.
    payload_manual = {**payload_auto, "dgt_label": "ECO"}
    res_manual = api_client.post("/api/v1/valuate", json=payload_manual)
    assert res_manual.status_code == 200
    assert res_manual.json()["vehicle"]["dgt_auto_computed"] is False
    assert res_manual.json()["vehicle"]["dgt_label"] == "ECO"

    # Marca y modelo no vistos en entrenamiento (manejo seguro de desconocidos).
    payload_unknown = {**payload_auto, "make": "MarcaNueva", "model": "ModeloZ", "province": "Soria"}
    res_unknown = api_client.post("/api/v1/valuate", json=payload_unknown)
    assert res_unknown.status_code == 200
    assert res_unknown.json()["prices"]["fair_price_eur"] >= 500


def test_valuate_invalid_fuel_returns_422(api_client: TestClient) -> None:
    res = api_client.post(
        "/api/v1/valuate",
        json={
            "make": "SEAT",
            "model": "Ibiza",
            "year": 2019,
            "km": 50000,
            "fuel": "Nuclear",
            "transmission": "Manual",
            "power_cv": 95,
            "province": "Madrid",
        },
    )
    assert res.status_code == 422


def test_generate_ad_endpoint_both_platforms(api_client: TestClient) -> None:
    for platform in ("wallapop", "coches_net"):
        res = api_client.post(
            "/api/v1/generate-ad",
            json={
                "vehicle": {
                    "make": "Volkswagen",
                    "model": "Golf",
                    "year": 2018,
                    "km": 105000,
                    "fuel": "Diésel",
                    "transmission": "Automático",
                    "power_cv": 115,
                    "province": "Barcelona",
                    "condition": "Bueno",
                },
                "suggested_price_eur": 15200,
                "fair_price_eur": 14100,
                "platform": platform,
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["platform"] == platform
        assert "15.200 €" in body["full_text"]


def test_missing_model_returns_503_while_ad_still_works(tmp_path: Path) -> None:
    test_app = create_app()
    missing_settings = Settings(
        _env_file=None,
        model_path=tmp_path / "does_not_exist.joblib",
        metrics_path=tmp_path / "missing_metrics.json",
    )
    test_app.dependency_overrides[get_settings] = lambda: missing_settings
    client = TestClient(test_app)

    assert client.get("/api/v1/catalog").status_code == 503
    assert client.get("/api/v1/model-info").status_code == 503
    assert (
        client.post(
            "/api/v1/valuate",
            json={
                "make": "SEAT",
                "model": "León",
                "year": 2020,
                "km": 60000,
                "fuel": "Gasolina",
                "transmission": "Manual",
                "power_cv": 130,
                "province": "Madrid",
            },
        ).status_code
        == 503
    )

    # El redactor local de anuncios funciona incluso sin artefacto ML.
    res_ad = client.post(
        "/api/v1/generate-ad",
        json={
            "vehicle": {
                "make": "SEAT",
                "model": "León",
                "year": 2020,
                "km": 60000,
                "fuel": "Gasolina",
                "transmission": "Manual",
                "power_cv": 130,
                "province": "Madrid",
            },
            "suggested_price_eur": 14900,
            "platform": "wallapop",
        },
    )
    assert res_ad.status_code == 200
