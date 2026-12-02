"""Tests unitarios de configuración de CalCar."""

from pathlib import Path

from app.config import Settings


def test_settings_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_name == "CalCar"
    assert settings.app_version == "0.1.0"
    assert settings.app_env == "development"
    assert settings.model_path == Path("models/car_price_pipeline.joblib")
    assert settings.metrics_path == Path("models/metrics.json")


def test_settings_overrides() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        model_path=Path("custom/model.joblib"),
    )
    assert settings.app_env == "production"
    assert settings.model_path == Path("custom/model.joblib")
