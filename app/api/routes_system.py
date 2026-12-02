"""Endpoints de sistema y utilidades base (healthcheck y etiqueta DGT)."""

from fastapi import APIRouter, Depends, HTTPException, Query

from app.config import Settings, get_settings
from app.schemas import DGTLabelResponse, HealthResponse
from app.services.dgt import calculate_dgt_label, get_dgt_metadata, normalize_fuel

router = APIRouter(prefix="/api/v1", tags=["system"])


@router.get("/health", response_model=HealthResponse, summary="Estado del servicio")
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Devuelve el estado de la API, disponibilidad del modelo ML y política BYOK."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        model_ready=settings.model_path.exists(),
        byok_required=not settings.server_ai_enabled,
        server_ai_enabled=settings.server_ai_enabled,
        default_openrouter_model=settings.openrouter_default_model,
        available_models=list(settings.openrouter_available_models),
        max_photos=settings.max_photos,
    )


@router.get("/dgt-label", response_model=DGTLabelResponse, summary="Calcular etiqueta DGT")
def get_dgt_label(
    year: int = Query(..., ge=1950, le=2035, description="Año de matriculación del vehículo"),
    fuel: str = Query(..., min_length=1, description="Combustible (Gasolina, Diésel, Híbrido, Eléctrico)"),
) -> DGTLabelResponse:
    """Calcula automáticamente el distintivo ambiental de la DGT para España."""
    try:
        canonical_fuel = normalize_fuel(fuel)
        label = calculate_dgt_label(year=year, fuel=canonical_fuel)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    metadata = get_dgt_metadata(label)
    return DGTLabelResponse(
        year=year,
        fuel=canonical_fuel,
        dgt_label=label,
        badge_name=metadata["badge_name"],
        color=metadata["color"],
        description=metadata["description"],
    )
