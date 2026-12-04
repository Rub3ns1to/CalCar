"""Punto de entrada de la aplicación FastAPI CalCar."""

from fastapi import Depends, FastAPI

from app.api.routes_system import router as system_router
from app.api.routes_valuation import router as valuation_router
from app.config import Settings, get_settings


def create_app() -> FastAPI:
    """Construye y configura la instancia principal de FastAPI."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Tasador de coches de segunda mano para particulares en España (100 % ML local con LightGBM). "
            "Fase 3: motor de tasación P2P, comparativa con compraventa, explicabilidad TreeSHAP, "
            "curva de depreciación a 3 años y redactor de anuncios."
        ),
    )
    application.include_router(system_router)
    application.include_router(valuation_router)

    @application.get("/", tags=["system"], summary="Información inicial")
    def root(cfg: Settings = Depends(get_settings)) -> dict[str, object]:
        return {
            "app_name": cfg.app_name,
            "version": cfg.app_version,
            "phase": "Fase 3 · Motor de tasación local y redactor de anuncios",
            "docs_url": "/docs",
            "health_url": "/api/v1/health",
            "endpoints": {
                "catalog": "/api/v1/catalog",
                "model_info": "/api/v1/model-info",
                "valuate": "/api/v1/valuate",
                "generate_ad": "/api/v1/generate-ad",
                "dgt_label": "/api/v1/dgt-label",
            },
        }

    return application


app = create_app()
