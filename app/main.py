"""Punto de entrada de la aplicación FastAPI CalCar."""

from fastapi import Depends, FastAPI

from app.api.routes_system import router as system_router
from app.config import Settings, get_settings


def create_app() -> FastAPI:
    """Construye y configura la instancia principal de FastAPI."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Tasador de coches de segunda mano para particulares en España (100 % ML local con LightGBM). "
            "Fase 1: núcleo API, configuración base y cálculo de distintivo DGT."
        ),
    )
    application.include_router(system_router)

    @application.get("/", tags=["system"], summary="Información inicial")
    def root(cfg: Settings = Depends(get_settings)) -> dict[str, object]:
        return {
            "app_name": cfg.app_name,
            "version": cfg.app_version,
            "phase": "Fase 1 · Base del proyecto",
            "docs_url": "/docs",
            "health_url": "/api/v1/health",
        }

    return application


app = create_app()
