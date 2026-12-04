"""Tests unitarios de la lógica de tasación, TreeSHAP y depreciación a 3 años."""

from pathlib import Path

import pytest

from app.config import Settings
from app.schemas import AestheticChecklist, ValuationRequest
from app.services.valuation_service import compute_condition_adjustment_pct, valuate_vehicle
from ml.train import train_and_save


@pytest.fixture(scope="module")
def trained_settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    tmp_dir: Path = tmp_path_factory.mktemp("phase3_ml")
    model_path = tmp_dir / "car_price_pipeline.joblib"
    metrics_path = tmp_dir / "metrics.json"
    train_and_save(
        output_model=model_path,
        output_metrics=metrics_path,
        synthetic_samples=1200,
        seed=42,
        force_synthetic=True,
    )
    return Settings(_env_file=None, model_path=model_path, metrics_path=metrics_path)


def test_valuation_price_hierarchy_and_dealer_comparison(trained_settings: Settings) -> None:
    req = ValuationRequest(
        make="SEAT",
        model="León",
        year=2020,
        km=65_000,
        fuel="Gasolina",
        transmission="Manual",
        power_cv=130,
        province="Madrid",
        condition="Bueno",
    )
    res = valuate_vehicle(req, trained_settings)

    assert res.vehicle.dgt_auto_computed is True
    assert res.vehicle.dgt_label == "C"

    p = res.prices
    assert p.fast_sale_price_eur < p.fair_min_eur < p.fair_price_eur < p.fair_max_eur < p.listing_price_eur
    assert p.negotiation_margin_eur == p.listing_price_eur - p.fair_price_eur

    d = res.dealer_comparison
    assert 15.0 <= d.dealer_discount_pct <= 25.0
    assert d.dealer_offer_min_eur <= d.dealer_offer_mid_eur <= d.dealer_offer_max_eur < p.fair_price_eur
    assert d.private_sale_savings_eur == p.fair_price_eur - d.dealer_offer_mid_eur
    assert d.private_sale_savings_min_eur <= d.private_sale_savings_eur <= d.private_sale_savings_max_eur


def test_condition_and_checklist_adjustment_bounds(trained_settings: Settings) -> None:
    base_kwargs = {
        "make": "Volkswagen",
        "model": "Golf",
        "year": 2019,
        "km": 80_000,
        "fuel": "Diésel",
        "transmission": "Automático",
        "power_cv": 150,
        "province": "Barcelona",
    }

    res_exc = valuate_vehicle(
        ValuationRequest(
            **base_kwargs,
            condition="Excelente",
            checklist=AestheticChecklist(
                bodywork_clean=True,
                interior_well_kept=True,
                tires_good=True,
                maintenance_up_to_date=True,
                single_owner=True,
            ),
        ),
        trained_settings,
    )
    res_good = valuate_vehicle(ValuationRequest(**base_kwargs, condition="Bueno"), trained_settings)
    res_reg = valuate_vehicle(ValuationRequest(**base_kwargs, condition="Regular"), trained_settings)

    assert res_exc.prices.fair_price_eur > res_good.prices.fair_price_eur > res_reg.prices.fair_price_eur
    assert res_exc.prices.condition_adjustment_pct == 8.75
    assert -12.0 <= res_reg.prices.condition_adjustment_pct <= 9.0

    # Verificar tope superior cuando se suma checklist completo sobre Bueno/Excelente.
    max_adj = compute_condition_adjustment_pct(
        "Excelente",
        AestheticChecklist(
            bodywork_clean=True,
            interior_well_kept=True,
            tires_good=True,
            maintenance_up_to_date=True,
            single_owner=True,
        ),
    )
    assert -12.0 <= max_adj <= 9.0


def test_treeshap_factors_and_3y_depreciation_curve(trained_settings: Settings) -> None:
    req = ValuationRequest(
        make="Toyota",
        model="Corolla",
        year=2021,
        km=50_000,
        fuel="Híbrido",
        transmission="Automático",
        power_cv=122,
        province="Valencia",
        condition="Bueno",
    )
    res = valuate_vehicle(req, trained_settings)

    # Suma de bloques ML TreeSHAP ~ ml_base_price_eur - base_market_reference_eur.
    ml_factors_sum = sum(f.impact_eur for f in res.factors if f.key != "condition")
    expected_delta = res.prices.ml_base_price_eur - res.base_market_reference_eur
    assert abs(ml_factors_sum - expected_delta) <= 15.0

    # Curva a 3 años: 4 puntos monotónicamente decrecientes en precio y crecientes en km.
    curve = res.depreciation_3y
    assert len(curve) == 4
    assert [pt.offset_years for pt in curve] == [0, 1, 2, 3]
    assert curve[0].estimated_price_eur == res.prices.fair_price_eur
    for prev, curr in zip(curve, curve[1:]):
        assert curr.estimated_price_eur <= prev.estimated_price_eur
        assert curr.estimated_km >= prev.estimated_km
        assert curr.cumulative_drop_eur == res.prices.fair_price_eur - curr.estimated_price_eur
