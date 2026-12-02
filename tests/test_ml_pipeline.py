"""Tests del generador sintético, cargador Kaggle y pipeline LightGBM."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.services.dgt import calculate_dgt_label
from ml.data_loader import load_and_clean_csv
from ml.schema import RAW_COLUMNS, build_model_features
from ml.synthetic_data import generate_synthetic_dataset
from ml.train import predict_from_bundle, train_and_save, transform_features


def test_synthetic_dataset_quality() -> None:
    df = generate_synthetic_dataset(n_samples=600, seed=123)
    assert list(df.columns) == RAW_COLUMNS
    assert len(df) == 600
    assert df.isna().sum().sum() == 0

    assert df["year"].between(2000, 2026).all()
    assert df["km"].between(1_500, 390_000).all()
    assert df["power_cv"].between(55, 550).all()
    assert df["price_eur"].between(1_200, 120_000).all()

    # Coherencia con normativa DGT oficial.
    for row in df.head(100).itertuples(index=False):
        assert row.dgt_label == calculate_dgt_label(int(row.year), str(row.fuel))

    teslas = df[df["make"] == "Tesla"]
    if not teslas.empty:
        assert (teslas["fuel"] == "Eléctrico").all()
        assert (teslas["transmission"] == "Automático").all()
        assert (teslas["dgt_label"] == "0").all()


def test_load_and_clean_kaggle_csv(tmp_path: Path) -> None:
    rows: list[dict[str, object]] = []
    for i in range(60):
        is_kw_row = i % 2 == 0
        rows.append(
            {
                "brand": "seat" if i % 3 == 0 else ("vw" if i % 3 == 1 else "toyota"),
                "modelo": "León" if i % 3 == 0 else ("Golf" if i % 3 == 1 else "Corolla"),
                "anio": 2014 + (i % 8),
                "kms": f"{45 + i * 2}.000 km",
                "combustible": "Hybrid" if i % 3 == 2 else ("Diesel" if i % 2 == 0 else "Petrol"),
                "shift": "Automatic" if i % 2 == 1 else "Manual",
                "power": "110 kW" if is_kw_row else "150 cv",
                "provincia": "Madrid" if i % 2 == 0 else "Barcelona",
                "precio": f"{12500 + i * 150} €",
                "is_professional": i % 2 == 0,
                "publish_date": "2021-01-10",
                "country": "Spain",
            }
        )

    # Fila duplicada exacta (debe eliminarse por deduplicación).
    rows.append(dict(rows[0]))

    # Outlier extremo de precio (debe eliminarse) y coche de otro país (debe filtrarse).
    rows.append(
        {
            "brand": "Audi",
            "modelo": "A3",
            "anio": 2020,
            "kms": "40.000 km",
            "combustible": "Gasolina",
            "shift": "Manual",
            "power": "150 cv",
            "provincia": "Madrid",
            "precio": "999999 €",
            "is_professional": True,
            "publish_date": "2021-01-10",
            "country": "Spain",
        }
    )
    rows.append(
        {
            "brand": "BMW",
            "modelo": "Serie 3",
            "anio": 2020,
            "kms": "30.000 km",
            "combustible": "Diesel",
            "shift": "Automatic",
            "power": "190 cv",
            "provincia": "Berlin",
            "precio": "32000 €",
            "is_professional": True,
            "publish_date": "2021-01-10",
            "country": "Germany",
        }
    )

    csv_path = tmp_path / "kaggle_spain_sample.csv"
    pd.DataFrame(rows).to_csv(csv_path, sep=";", index=False, encoding="utf-8")

    df_clean, report = load_and_clean_csv(csv_path)
    assert list(df_clean.columns) == RAW_COLUMNS
    assert len(df_clean) == 60
    assert report["source"] == "kaggle_csv"
    assert report["country_filtered_to_spain"] is True
    assert report["dgt_auto_computed"] == 60
    assert report["duplicates_removed"] == 1
    assert report["snapshot_year"] == 2021
    assert report["p2p_dealer_ratio"] is not None
    assert report["market_inflation_factor"] == 1.1

    # Conversión de 110 kW -> ~150 CV y normalización de VW -> Volkswagen.
    assert (df_clean["power_cv"] == 150).all()
    assert "Volkswagen" in set(df_clean["make"])
    assert "SEAT" in set(df_clean["make"])
    assert set(df_clean["fuel"]) <= {"Gasolina", "Diésel", "Híbrido", "Eléctrico"}


def test_train_predict_and_shap_contributions(tmp_path: Path) -> None:
    model_path = tmp_path / "car_price_pipeline.joblib"
    metrics_path = tmp_path / "metrics.json"

    metrics_payload = train_and_save(
        output_model=model_path,
        output_metrics=metrics_path,
        synthetic_samples=1500,
        seed=42,
        force_synthetic=True,
    )

    assert model_path.exists()
    assert metrics_path.exists()

    saved_metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert saved_metrics["metrics"]["r2"] > 0.80
    assert saved_metrics["metrics"]["mae_eur"] > 0
    assert saved_metrics["metrics"]["rmse_eur"] >= saved_metrics["metrics"]["mae_eur"]
    assert saved_metrics["metrics"]["mape_pct"] < 25.0
    assert saved_metrics["shap_ready"] is True

    bundle = joblib.load(model_path)

    # Inferencia segura incluso con categorías no vistas en entrenamiento.
    unknown_car = pd.DataFrame(
        [
            {
                "make": "MarcaInventada",
                "model": "ModeloX",
                "year": 2020,
                "km": 60000,
                "fuel": "Gasolina",
                "transmission": "Manual",
                "power_cv": 130,
                "dgt_label": "C",
                "province": "Atlántida",
            }
        ]
    )
    unknown_pred = predict_from_bundle(bundle, unknown_car)
    assert unknown_pred.shape == (1,)
    assert np.isfinite(unknown_pred[0]) and unknown_pred[0] >= 500.0

    # Cordura económica: más nuevo y con menos km debe valer más.
    pair_df = pd.DataFrame(
        [
            {
                "make": "Volkswagen",
                "model": "Golf",
                "year": 2022,
                "km": 35000,
                "fuel": "Gasolina",
                "transmission": "Automático",
                "power_cv": 150,
                "dgt_label": "C",
                "province": "Madrid",
            },
            {
                "make": "Volkswagen",
                "model": "Golf",
                "year": 2015,
                "km": 170000,
                "fuel": "Gasolina",
                "transmission": "Automático",
                "power_cv": 150,
                "dgt_label": "C",
                "province": "Madrid",
            },
        ]
    )
    pair_preds = predict_from_bundle(bundle, pair_df)
    assert pair_preds[0] > pair_preds[1]

    # Verificar suma exacta de contribuciones TreeSHAP (pred_contrib=True).
    feats = build_model_features(pair_df, reference_year=bundle["reference_year"])
    X_pair = transform_features(bundle["encoder"], feats)
    pred_log = bundle["model"].predict(X_pair)
    contrib = bundle["model"].predict(X_pair, pred_contrib=True)
    assert contrib.shape == (2, X_pair.shape[1] + 1)
    assert np.allclose(contrib.sum(axis=1), pred_log, atol=1e-5)
    assert metrics_payload["dataset"]["clean_rows"] == 1500


def test_temporal_drift_car_age_extrapolation(tmp_path: Path) -> None:
    rng = np.random.default_rng(7)
    rows: list[dict[str, object]] = []
    for i in range(180):
        year = int(rng.integers(2012, 2022))
        age = 2021 - year
        km = int(max(5_000, age * 14_000 + rng.normal(0, 8_000)))
        make = "SEAT" if i % 2 == 0 else "Volkswagen"
        model = "León" if make == "SEAT" else "Golf"
        base = 22_000 if make == "SEAT" else 25_000
        price = round(max(4_000.0, base * np.exp(-0.13 * age) * np.exp(-0.002 * (km / 1_000.0))), 0)
        rows.append(
            {
                "make": make,
                "model": model,
                "year": year,
                "kms": km,
                "fuel": "Gasolina",
                "shift": "Manual",
                "power": 130,
                "province": "Madrid",
                "price": price,
                "publish_date": "2021-01-15",
                "country": "Spain",
            }
        )

    csv_path = tmp_path / "snapshot_2021.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False, encoding="utf-8")

    model_path = tmp_path / "model.joblib"
    metrics_path = tmp_path / "metrics.json"
    train_and_save(
        csv_path=csv_path,
        output_model=model_path,
        output_metrics=metrics_path,
        reference_year=2026,
        seed=42,
    )

    bundle = joblib.load(model_path)
    assert bundle["training_snapshot_year"] == 2021
    assert bundle["reference_year"] == 2026

    probe = pd.DataFrame(
        [
            {
                "make": "SEAT",
                "model": "León",
                "year": 2024,
                "km": 25_000,
                "fuel": "Gasolina",
                "transmission": "Manual",
                "power_cv": 130,
                "dgt_label": "C",
                "province": "Madrid",
            },
            {
                "make": "SEAT",
                "model": "León",
                "year": 2018,
                "km": 120_000,
                "fuel": "Gasolina",
                "transmission": "Manual",
                "power_cv": 130,
                "dgt_label": "C",
                "province": "Madrid",
            },
        ]
    )
    preds = predict_from_bundle(bundle, probe)
    assert preds[0] > preds[1]
