"""Punto de entrada de la aplicación FastAPI CalCar."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes_system import router as system_router
from app.api.routes_valuation import router as valuation_router
from app.config import get_settings

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def create_app() -> FastAPI:
    """Construye y configura la instancia principal de FastAPI."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Tasador de coches de segunda mano para particulares en España (100 % ML local con LightGBM). "
            "Fase 4: interfaz web deportiva, motor de tasación P2P, explicabilidad TreeSHAP, "
            "curva de depreciación a 3 años y redactor de anuncios."
        ),
    )
    application.include_router(system_router)
    application.include_router(valuation_router)

    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @application.get("/", include_in_schema=False)
    def root() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return application


app = create_app()
