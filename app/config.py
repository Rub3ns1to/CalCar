"""Configuración de la aplicación y resolución segura de claves BYOK."""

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

    app_name: str = "AutoJusto"
    app_version: str = "0.1.0"
    app_env: Literal["development", "production", "test"] = "development"
    log_level: str = "INFO"

    # Seguridad BYOK: en producción el servidor no expone ninguna clave propia.
    allow_server_api_key: bool = False
    openrouter_api_key: str = ""

    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_default_model: str = "google/gemini-2.5-flash"
    openrouter_available_models: tuple[str, ...] = (
        "google/gemini-2.5-flash",
        "google/gemini-2.5-flash-lite",
        "openai/gpt-4o-mini",
        "openai/gpt-5-nano",
        "openai/gpt-5-mini",
    )

    max_photos: int = 20
    max_photo_size_mb: int = 5

    model_path: Path = Path("models/car_price_pipeline.joblib")
    metrics_path: Path = Path("models/metrics.json")

    @property
    def server_ai_enabled(self) -> bool:
        """Indica si el servidor tiene habilitada y configurada una clave propia."""
        return bool(self.allow_server_api_key and self.openrouter_api_key.strip())

    def resolve_openrouter_api_key(self, client_api_key: str | None) -> str | None:
        """Devuelve la clave enviada por el cliente o el respaldo del servidor solo si está permitido."""
        if client_api_key and client_api_key.strip():
            return client_api_key.strip()
        if self.server_ai_enabled:
            return self.openrouter_api_key.strip()
        return None


@lru_cache
def get_settings() -> Settings:
    """Devuelve la instancia cacheada de configuración."""
    return Settings()
