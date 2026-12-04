"""Endpoints de tasación, catálogo, métricas del modelo y redactor de anuncios."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.config import Settings, get_settings
from app.schemas import (
    AdGenerationRequest,
    AdGenerationResponse,
    CatalogResponse,
    ModelInfoResponse,
    ValuationRequest,
    ValuationResponse,
)
from app.services.ad_generator import generate_classified_ad
from app.services.valuation_service import (
    ModelNotReadyError,
    get_catalog_data,
    get_model_info,
    valuate_vehicle,
)

router = APIRouter(prefix="/api/v1", tags=["valuation"])


@router.get("/catalog", response_model=CatalogResponse, summary="Catálogo y ejemplos")
def catalog(settings: Settings = Depends(get_settings)) -> CatalogResponse:
    """Devuelve marcas, modelos, provincias y coches de ejemplo del modelo entrenado."""
    try:
        return get_catalog_data(settings)
    except ModelNotReadyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/model-info", response_model=ModelInfoResponse, summary="Métricas del modelo ML")
def model_info(settings: Settings = Depends(get_settings)) -> ModelInfoResponse:
    """Devuelve las métricas de evaluación y la importancia de variables del modelo."""
    try:
        return get_model_info(settings)
    except ModelNotReadyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/valuate", response_model=ValuationResponse, summary="Tasar vehículo entre particulares")
def valuate(
    payload: ValuationRequest,
    settings: Settings = Depends(get_settings),
) -> ValuationResponse:
    """Calcula precios P2P, comparativa con compraventa, explicabilidad y depreciación a 3 años."""
    try:
        return valuate_vehicle(payload, settings)
    except ModelNotReadyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip() or "unknown"
    return request.client.host if request.client else "unknown"


@router.post("/generate-ad", response_model=AdGenerationResponse, summary="Redactar anuncio")
def generate_ad(
    payload: AdGenerationRequest,
    http_request: Request,
    settings: Settings = Depends(get_settings),
) -> AdGenerationResponse:
    """Redacta un anuncio estructurado listo para publicar en Wallapop o Coches.net."""
    try:
        return generate_classified_ad(
            payload,
            settings=settings,
            client_ip=_extract_client_ip(http_request),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
