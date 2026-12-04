"""Esquemas Pydantic de entrada y salida para la API."""

from typing import Literal

from pydantic import BaseModel, Field

from app.services.dgt import DGTLabel, FuelType

ConditionType = Literal["Excelente", "Bueno", "Regular"]
TransmissionType = Literal["Manual", "Automático"]
AdPlatform = Literal["wallapop", "coches_net"]


class HealthResponse(BaseModel):
    """Estado general del servicio y disponibilidad del modelo ML."""

    status: Literal["ok"]
    app_name: str
    version: str
    environment: str
    model_ready: bool
    external_api_required: bool = False


class DGTLabelResponse(BaseModel):
    """Resultado del cálculo automático de distintivo ambiental DGT."""

    year: int
    fuel: FuelType
    dgt_label: DGTLabel
    badge_name: str
    color: str
    description: str


class AestheticChecklist(BaseModel):
    """Checklist opcional de estado estético y mantenimiento del vehículo."""

    bodywork_clean: bool = False
    interior_well_kept: bool = False
    tires_good: bool = False
    maintenance_up_to_date: bool = False
    single_owner: bool = False


class ValuationRequest(BaseModel):
    """Datos del vehículo introducidos por el usuario para tasar."""

    make: str = Field(..., min_length=1, max_length=60)
    model: str = Field(..., min_length=1, max_length=80)
    year: int = Field(..., ge=1995, le=2026)
    km: int = Field(..., ge=0, le=500_000)
    fuel: str = Field(..., min_length=1)
    transmission: str = Field(..., min_length=1)
    power_cv: int = Field(..., ge=45, le=650)
    dgt_label: DGTLabel | None = None
    province: str = Field(..., min_length=1, max_length=80)
    condition: ConditionType = "Bueno"
    checklist: AestheticChecklist = Field(default_factory=AestheticChecklist)


class NormalizedVehicleSummary(BaseModel):
    """Resumen normalizado del vehículo evaluado."""

    make: str
    model: str
    year: int
    car_age: int
    km: int
    fuel: FuelType
    transmission: TransmissionType
    power_cv: int
    dgt_label: DGTLabel
    dgt_auto_computed: bool
    dgt_badge_name: str
    dgt_color: str
    province: str
    condition: ConditionType


class PriceBreakdown(BaseModel):
    """Desglose de precios recomendados entre particulares."""

    ml_base_price_eur: float
    condition_adjustment_pct: float
    condition_adjustment_eur: int
    fast_sale_price_eur: int
    fair_price_eur: int
    fair_min_eur: int
    fair_max_eur: int
    listing_price_eur: int
    negotiation_margin_eur: int
    negotiation_margin_pct: float


class DealerComparison(BaseModel):
    """Comparativa orientativa frente a oferta de compraventa profesional."""

    dealer_offer_mid_eur: int
    dealer_offer_min_eur: int
    dealer_offer_max_eur: int
    dealer_discount_pct: float
    discount_range_pct: tuple[int, int] = (15, 25)
    private_sale_savings_eur: int
    private_sale_savings_min_eur: int
    private_sale_savings_max_eur: int


class FactorImpact(BaseModel):
    """Contribución estimada en euros de cada bloque de factores al precio."""

    key: str
    label: str
    impact_eur: int
    direction: Literal["positive", "negative", "neutral"]
    detail: str


class DepreciationPoint(BaseModel):
    """Punto de la curva estimada de depreciación a 3 años."""

    offset_years: int
    year: int
    label: str
    estimated_km: int
    estimated_price_eur: int
    cumulative_drop_eur: int
    cumulative_drop_pct: float


class ValuationResponse(BaseModel):
    """Respuesta completa del dashboard de tasación."""

    vehicle: NormalizedVehicleSummary
    prices: PriceBreakdown
    dealer_comparison: DealerComparison
    base_market_reference_eur: int
    factors: list[FactorImpact]
    depreciation_3y: list[DepreciationPoint]
    estimated_annual_km: int
    model_typical_error_eur: float | None = None


class SampleCar(BaseModel):
    """Vehículo preconfigurado para pruebas rápidas en la interfaz."""

    label: str
    payload: ValuationRequest


class CatalogResponse(BaseModel):
    """Catálogo disponible en el modelo entrenado y vehículos de ejemplo."""

    makes: list[str]
    models_by_make: dict[str, list[str]]
    provinces: list[str]
    fuels: list[str]
    transmissions: list[str]
    dgt_labels: list[str]
    year_min: int
    year_max: int
    power_median_by_make_model: dict[str, int]
    sample_cars: list[SampleCar]


class ModelInfoResponse(BaseModel):
    """Metadatos y métricas del modelo LightGBM en producción."""

    model_type: str
    trained_at_utc: str
    reference_year: int
    training_snapshot_year: int
    dataset_source: str
    clean_rows: int
    metrics: dict[str, float]
    feature_importance: dict[str, float]
    shap_ready: bool


class AdGenerationRequest(BaseModel):
    """Solicitud para redactar un anuncio listo para publicar."""

    vehicle: ValuationRequest
    suggested_price_eur: int = Field(..., ge=500, le=200_000)
    fair_price_eur: int | None = None
    platform: AdPlatform = "wallapop"
    extra_notes: str | None = Field(default=None, max_length=400)


class AdGenerationResponse(BaseModel):
    """Anuncio redactado y estructurado listo para copiar al portapapeles."""

    platform: AdPlatform
    title: str
    body: str
    full_text: str
    highlights: list[str]
    suggested_price_eur: int
    generator_mode: Literal["local_smart_template", "hybrid_gemini_notes"] = "local_smart_template"
