"""Servicio de tasación local con LightGBM, explicabilidad TreeSHAP y depreciación."""

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.config import Settings
from app.schemas import (
    AestheticChecklist,
    CatalogResponse,
    ConditionType,
    DealerComparison,
    DepreciationPoint,
    FactorImpact,
    ModelInfoResponse,
    NormalizedVehicleSummary,
    PriceBreakdown,
    SampleCar,
    ValuationRequest,
    ValuationResponse,
)
from app.services.dgt import calculate_dgt_label, get_dgt_metadata, normalize_fuel
from ml.schema import (
    DEFAULT_REFERENCE_YEAR,
    MODEL_FEATURES,
    build_model_features,
    normalize_make,
    normalize_model,
    normalize_province,
    normalize_raw_transmission,
)
from ml.train import predict_from_bundle, transform_features


class ModelNotReadyError(RuntimeError):
    """Error lanzado cuando el artefacto entrenado (.joblib) aún no está disponible."""


_BUNDLE_CACHE: dict[str, tuple[int, dict[str, Any]]] = {}


def load_model_bundle(model_path: Path) -> dict[str, Any]:
    """Carga el bundle entrenado cacheándolo por ruta y fecha de modificación."""
    if not model_path.exists():
        raise ModelNotReadyError(
            f"El modelo ML no está disponible en '{model_path}'. Ejecuta `python -m ml.train` primero."
        )

    resolved = str(model_path.resolve())
    mtime_ns = model_path.stat().st_mtime_ns
    cached = _BUNDLE_CACHE.get(resolved)
    if cached is not None and cached[0] == mtime_ns:
        return cached[1]

    bundle = joblib.load(model_path)
    _BUNDLE_CACHE[resolved] = (mtime_ns, bundle)
    return bundle


def load_metrics_payload(metrics_path: Path, model_path: Path | None = None) -> dict[str, Any]:
    """Carga las métricas del modelo desde metrics.json o desde el propio bundle."""
    if metrics_path.exists():
        return json.loads(metrics_path.read_text(encoding="utf-8"))
    if model_path is not None and model_path.exists():
        bundle = load_model_bundle(model_path)
        if "metrics" in bundle:
            return dict(bundle["metrics"])
    raise ModelNotReadyError(
        f"No se encontraron las métricas del modelo en '{metrics_path}'. Ejecuta `python -m ml.train`."
    )


def compute_condition_adjustment_pct(
    condition: ConditionType,
    checklist: AestheticChecklist,
) -> float:
    """Calcula el ajuste porcentual combinado de estado declarado y checklist."""
    base_map: dict[ConditionType, float] = {
        "Excelente": 5.0,
        "Bueno": 0.0,
        "Regular": -10.0,
    }
    base_pct = base_map[condition]

    checklist_pct = 0.0
    if checklist.bodywork_clean:
        checklist_pct += 2.0
    if checklist.interior_well_kept:
        checklist_pct += 1.5
    if checklist.tires_good:
        checklist_pct += 1.0
    if checklist.maintenance_up_to_date:
        checklist_pct += 1.5
    if checklist.single_owner:
        checklist_pct += 1.5

    # Evitar doble bonificación cuando ya se declara estado Excelente.
    if condition == "Excelente":
        checklist_pct *= 0.5

    total = float(np.clip(base_pct + checklist_pct, -12.0, 9.0))
    return round(total, 2)


def _round_to_50(value: float) -> int:
    return max(500, int(round(value / 50.0) * 50))


def _direction_from_eur(impact_eur: int) -> str:
    if impact_eur >= 25:
        return "positive"
    if impact_eur <= -25:
        return "negative"
    return "neutral"


def _format_km_short(km: int) -> str:
    return f"{km:,}".replace(",", ".") + " km"


def _build_default_sample_cars() -> list[SampleCar]:
    return [
        SampleCar(
            label="SEAT León 2020 · Gasolina 130 CV (Madrid)",
            payload=ValuationRequest(
                make="SEAT",
                model="León",
                year=2020,
                km=68_000,
                fuel="Gasolina",
                transmission="Manual",
                power_cv=130,
                dgt_label="C",
                province="Madrid",
                condition="Bueno",
                checklist=AestheticChecklist(
                    bodywork_clean=True,
                    maintenance_up_to_date=True,
                ),
            ),
        ),
        SampleCar(
            label="Volkswagen Golf 2018 · Diésel 115 CV (Barcelona)",
            payload=ValuationRequest(
                make="Volkswagen",
                model="Golf",
                year=2018,
                km=105_000,
                fuel="Diésel",
                transmission="Automático",
                power_cv=115,
                dgt_label="C",
                province="Barcelona",
                condition="Bueno",
                checklist=AestheticChecklist(
                    interior_well_kept=True,
                    maintenance_up_to_date=True,
                ),
            ),
        ),
        SampleCar(
            label="Toyota Corolla 2021 · Híbrido 122 CV ECO (Valencia)",
            payload=ValuationRequest(
                make="Toyota",
                model="Corolla",
                year=2021,
                km=54_000,
                fuel="Híbrido",
                transmission="Automático",
                power_cv=122,
                dgt_label="ECO",
                province="Valencia",
                condition="Excelente",
                checklist=AestheticChecklist(
                    bodywork_clean=True,
                    interior_well_kept=True,
                    tires_good=True,
                    maintenance_up_to_date=True,
                    single_owner=True,
                ),
            ),
        ),
    ]


def get_catalog_data(settings: Settings) -> CatalogResponse:
    """Devuelve el catálogo de valores del modelo junto con ejemplos preconfigurados."""
    bundle = load_model_bundle(settings.model_path)
    cat = bundle["catalog"]
    return CatalogResponse(
        makes=list(cat["makes"]),
        models_by_make={k: list(v) for k, v in cat["models_by_make"].items()},
        provinces=list(cat["provinces"]),
        fuels=list(cat["fuels"]),
        transmissions=list(cat["transmissions"]),
        dgt_labels=list(cat["dgt_labels"]),
        year_min=int(cat["year_min"]),
        year_max=int(cat["year_max"]),
        power_median_by_make_model={k: int(v) for k, v in cat["power_median_by_make_model"].items()},
        sample_cars=_build_default_sample_cars(),
    )


def get_model_info(settings: Settings) -> ModelInfoResponse:
    """Devuelve las métricas de evaluación e importancia de variables del modelo."""
    payload = load_metrics_payload(settings.metrics_path, settings.model_path)
    dataset_info = payload.get("dataset", {})
    return ModelInfoResponse(
        model_type=str(payload.get("model_type", "LGBMRegressor")),
        trained_at_utc=str(payload.get("trained_at_utc", "")),
        reference_year=int(payload.get("reference_year", DEFAULT_REFERENCE_YEAR)),
        training_snapshot_year=int(
            payload.get("training_snapshot_year", payload.get("reference_year", DEFAULT_REFERENCE_YEAR))
        ),
        dataset_source=str(dataset_info.get("source", "unknown")),
        clean_rows=int(dataset_info.get("clean_rows", 0)),
        metrics={k: float(v) for k, v in payload.get("metrics", {}).items()},
        feature_importance={k: float(v) for k, v in payload.get("feature_importance", {}).items()},
        shap_ready=bool(payload.get("shap_ready", False)),
    )


def valuate_vehicle(request: ValuationRequest, settings: Settings) -> ValuationResponse:
    """Ejecuta la tasación completa entre particulares, TreeSHAP y depreciación a 3 años."""
    bundle = load_model_bundle(settings.model_path)
    ref_year = int(bundle.get("reference_year", DEFAULT_REFERENCE_YEAR))

    make = normalize_make(request.make)
    model_name = normalize_model(request.model)
    if not make or not model_name:
        raise ValueError("La marca y el modelo no pueden estar vacíos.")

    fuel = normalize_fuel(request.fuel)
    transmission = normalize_raw_transmission(request.transmission)
    if transmission is None:
        raise ValueError("Transmisión no válida. Usa 'Manual' o 'Automático'.")

    province = normalize_province(request.province)
    dgt_auto_computed = request.dgt_label is None
    dgt_label = request.dgt_label or calculate_dgt_label(year=request.year, fuel=fuel)
    dgt_meta = get_dgt_metadata(dgt_label)
    car_age = max(0, ref_year - request.year)

    raw_row = {
        "make": make,
        "model": model_name,
        "year": request.year,
        "km": request.km,
        "fuel": fuel,
        "transmission": transmission,
        "power_cv": request.power_cv,
        "dgt_label": dgt_label,
        "province": province,
    }
    raw_df = pd.DataFrame([raw_row])
    features_df = build_model_features(raw_df, reference_year=ref_year)
    X_row = transform_features(bundle["encoder"], features_df)

    # 1. Inferencia tabular LightGBM + contribuciones TreeSHAP exactas.
    lgb_model = bundle["model"]
    pred_log = float(lgb_model.predict(X_row)[0])
    ml_base_price_eur = max(500.0, float(np.expm1(pred_log)))

    contrib = lgb_model.predict(X_row, pred_contrib=True)[0]
    base_log = float(contrib[-1])
    phi = contrib[:-1].astype(float)
    base_market_ref = max(500.0, float(np.expm1(base_log)))

    # 2. Ajuste por estado declarado y checklist estético.
    adj_pct = compute_condition_adjustment_pct(request.condition, request.checklist)
    fair_price_eur = _round_to_50(ml_base_price_eur * (1.0 + adj_pct / 100.0))
    condition_adj_eur = int(round(fair_price_eur - ml_base_price_eur))

    # 3. Rangos P2P (venta rápida, justo de mercado, publicación con margen de negociación).
    if fair_price_eur >= 600:
        fair_min_eur = max(500, min(fair_price_eur - 50, _round_to_50(fair_price_eur * 0.96)))
        fair_max_eur = max(fair_price_eur + 50, _round_to_50(fair_price_eur * 1.04))
    else:
        fair_min_eur = 500
        fair_max_eur = 550

    fast_sale_price_eur = (
        max(500, min(fair_min_eur - 50, _round_to_50(fair_price_eur * 0.92)))
        if fair_min_eur > 550
        else 500
    )

    margin_rate = 0.09 if fair_price_eur < 6_000 else 0.08
    listing_price_eur = max(fair_max_eur + 50, _round_to_50(fair_price_eur * (1.0 + margin_rate)))
    negotiation_margin_eur = listing_price_eur - fair_price_eur
    negotiation_margin_pct = round((negotiation_margin_eur / fair_price_eur) * 100.0, 1)

    # 4. Comparativa con compraventa profesional (15-25 % de descuento).
    dealer_discount_pct = 20.0
    if car_age >= 10 or request.km >= 180_000 or dgt_label == "Sin etiqueta":
        dealer_discount_pct += 2.5
    elif dgt_label in ("0", "ECO") and car_age <= 5 and request.km <= 80_000:
        dealer_discount_pct -= 2.0
    dealer_discount_pct = round(float(np.clip(dealer_discount_pct, 17.0, 23.0)), 1)

    dealer_offer_mid_eur = _round_to_50(fair_price_eur * (1.0 - dealer_discount_pct / 100.0))
    dealer_offer_min_eur = _round_to_50(fair_price_eur * 0.75)
    dealer_offer_max_eur = _round_to_50(fair_price_eur * 0.85)

    private_sale_savings_eur = max(0, fair_price_eur - dealer_offer_mid_eur)
    private_sale_savings_min_eur = max(0, fair_price_eur - dealer_offer_max_eur)
    private_sale_savings_max_eur = max(0, fair_price_eur - dealer_offer_min_eur)

    # 5. Explicabilidad visual (agrupación de contribuciones TreeSHAP en euros).
    delta_ml_eur = ml_base_price_eur - base_market_ref
    phi_sum = float(phi.sum())
    if abs(phi_sum) > 1e-9:
        eur_contribs = delta_ml_eur * (phi / phi_sum)
    else:
        eur_contribs = np.zeros_like(phi)

    feature_names = list(bundle.get("model_features", MODEL_FEATURES))
    feat_idx = {name: idx for idx, name in enumerate(feature_names)}

    def _sum_group(keys: tuple[str, ...]) -> int:
        total = sum(float(eur_contribs[feat_idx[k]]) for k in keys if k in feat_idx)
        return int(round(total))

    mm_eur = _sum_group(("make", "model", "make_model"))
    age_eur = _sum_group(("car_age",))
    km_eur = _sum_group(("km", "km_per_year"))
    powertrain_eur = _sum_group(("power_cv", "fuel", "transmission"))
    dgt_eur = _sum_group(("dgt_label",))
    prov_eur = _sum_group(("province",))

    factors = [
        FactorImpact(
            key="make_model",
            label="Marca y modelo",
            impact_eur=mm_eur,
            direction=_direction_from_eur(mm_eur),  # type: ignore[arg-type]
            detail=f"{make} {model_name}",
        ),
        FactorImpact(
            key="age",
            label="Antigüedad",
            impact_eur=age_eur,
            direction=_direction_from_eur(age_eur),  # type: ignore[arg-type]
            detail=f"Matriculado en {request.year} ({car_age} años)",
        ),
        FactorImpact(
            key="mileage",
            label="Kilometraje",
            impact_eur=km_eur,
            direction=_direction_from_eur(km_eur),  # type: ignore[arg-type]
            detail=_format_km_short(request.km),
        ),
        FactorImpact(
            key="powertrain",
            label="Potencia, combustible y cambio",
            impact_eur=powertrain_eur,
            direction=_direction_from_eur(powertrain_eur),  # type: ignore[arg-type]
            detail=f"{request.power_cv} CV · {fuel} · {transmission}",
        ),
        FactorImpact(
            key="dgt",
            label="Etiqueta DGT",
            impact_eur=dgt_eur,
            direction=_direction_from_eur(dgt_eur),  # type: ignore[arg-type]
            detail=dgt_meta["badge_name"],
        ),
        FactorImpact(
            key="province",
            label="Mercado provincial",
            impact_eur=prov_eur,
            direction=_direction_from_eur(prov_eur),  # type: ignore[arg-type]
            detail=province,
        ),
        FactorImpact(
            key="condition",
            label="Estado y mantenimiento",
            impact_eur=condition_adj_eur,
            direction=_direction_from_eur(condition_adj_eur),  # type: ignore[arg-type]
            detail=f"Estado {request.condition} ({adj_pct:+.1f} %)",
        ),
    ]
    factors.sort(key=lambda item: abs(item.impact_eur), reverse=True)

    # 6. Curva estimada de depreciación para los próximos 3 años.
    if car_age >= 1:
        est_annual_km = int(np.clip(round((request.km / car_age) / 500.0) * 500, 8_000, 22_000))
    else:
        est_annual_km = 13_500

    depreciation_3y: list[DepreciationPoint] = [
        DepreciationPoint(
            offset_years=0,
            year=ref_year,
            label=f"{ref_year} (Hoy)",
            estimated_km=request.km,
            estimated_price_eur=fair_price_eur,
            cumulative_drop_eur=0,
            cumulative_drop_pct=0.0,
        )
    ]

    prev_price = fair_price_eur
    for offset in (1, 2, 3):
        sim_km = min(500_000, request.km + offset * est_annual_km)
        sim_row = dict(raw_row)
        sim_row["year"] = request.year - offset
        sim_row["km"] = sim_km
        sim_df = pd.DataFrame([sim_row])

        ml_future = float(predict_from_bundle(bundle, sim_df)[0])
        raw_future = ml_future * (1.0 + adj_pct / 100.0)

        lower_bound = max(500.0, prev_price * 0.78)
        upper_bound = max(500.0, prev_price * 0.965)
        clamped_future = float(np.clip(raw_future, lower_bound, upper_bound))
        price_t = min(prev_price, _round_to_50(clamped_future))

        drop_eur = max(0, fair_price_eur - price_t)
        drop_pct = round((drop_eur / fair_price_eur) * 100.0, 1)

        depreciation_3y.append(
            DepreciationPoint(
                offset_years=offset,
                year=ref_year + offset,
                label=f"{ref_year + offset} (+{offset}a)",
                estimated_km=sim_km,
                estimated_price_eur=price_t,
                cumulative_drop_eur=drop_eur,
                cumulative_drop_pct=drop_pct,
            )
        )
        prev_price = price_t

    bundle_metrics = bundle.get("metrics", {}).get("metrics", {})
    typical_err = bundle_metrics.get("median_ae_eur")

    return ValuationResponse(
        vehicle=NormalizedVehicleSummary(
            make=make,
            model=model_name,
            year=request.year,
            car_age=car_age,
            km=request.km,
            fuel=fuel,
            transmission=transmission,
            power_cv=request.power_cv,
            dgt_label=dgt_label,
            dgt_auto_computed=dgt_auto_computed,
            dgt_badge_name=dgt_meta["badge_name"],
            dgt_color=dgt_meta["color"],
            province=province,
            condition=request.condition,
        ),
        prices=PriceBreakdown(
            ml_base_price_eur=round(ml_base_price_eur, 2),
            condition_adjustment_pct=adj_pct,
            condition_adjustment_eur=condition_adj_eur,
            fast_sale_price_eur=fast_sale_price_eur,
            fair_price_eur=fair_price_eur,
            fair_min_eur=fair_min_eur,
            fair_max_eur=fair_max_eur,
            listing_price_eur=listing_price_eur,
            negotiation_margin_eur=negotiation_margin_eur,
            negotiation_margin_pct=negotiation_margin_pct,
        ),
        dealer_comparison=DealerComparison(
            dealer_offer_mid_eur=dealer_offer_mid_eur,
            dealer_offer_min_eur=dealer_offer_min_eur,
            dealer_offer_max_eur=dealer_offer_max_eur,
            dealer_discount_pct=dealer_discount_pct,
            discount_range_pct=(15, 25),
            private_sale_savings_eur=private_sale_savings_eur,
            private_sale_savings_min_eur=private_sale_savings_min_eur,
            private_sale_savings_max_eur=private_sale_savings_max_eur,
        ),
        base_market_reference_eur=int(round(base_market_ref)),
        factors=factors,
        depreciation_3y=depreciation_3y,
        estimated_annual_km=est_annual_km,
        model_typical_error_eur=float(typical_err) if typical_err is not None else None,
    )
