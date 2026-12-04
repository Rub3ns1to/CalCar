"""Configuración de la aplicación CalCar."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Ajustes de la aplicación cargados desde variables de entorno o `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CalCar"
    app_version: str = "0.1.0"
    app_env: Literal["development", "production", "test"] = "development"
    log_level: str = "INFO"

    model_path: Path = Path("models/car_price_pipeline.joblib")
    metrics_path: Path = Path("models/metrics.json")

    # Pulido opcional de notas del anuncio con Google AI Studio (100 % opcional, sin tarjeta en plan gratuito).
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"
    gemini_timeout_seconds: float = 4.0
    gemini_rate_limit_per_hour: int = 10

    @property
    def gemini_notes_enabled(self) -> bool:
        """Indica si está configurada una clave de Google AI Studio para pulir notas."""
        return bool(self.gemini_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    """Devuelve la instancia cacheada de configuración."""
    return Settings()
