"""Entrenamiento del modelo LightGBM y exportación de artefactos para CalCar."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    median_absolute_error,
    r2_score,
    root_mean_squared_error,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OrdinalEncoder

from app.services.dgt import VALID_DGT_LABELS, VALID_FUELS
from ml.data_loader import load_training_dataset
from ml.schema import (
    CATEGORICAL_FEATURES,
    DEFAULT_REFERENCE_YEAR,
    MODEL_FEATURES,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
    VALID_TRANSMISSIONS,
    build_model_features,
)


def transform_features(encoder: OrdinalEncoder, df_features: pd.DataFrame) -> np.ndarray:
    """Codifica categóricas y concatena numéricas en el orden exacto del modelo."""
    cat_encoded = encoder.transform(df_features[CATEGORICAL_FEATURES].astype(str))
    num_values = df_features[NUMERIC_FEATURES].to_numpy(dtype=np.float64)
    return np.hstack([cat_encoded, num_values])


def predict_from_bundle(bundle: dict[str, Any], raw_df: pd.DataFrame) -> np.ndarray:
    """Predice precios en euros a partir del bundle entrenado y un DataFrame crudo."""
    reference_year = int(bundle.get("reference_year", DEFAULT_REFERENCE_YEAR))
    df_features = build_model_features(raw_df, reference_year=reference_year)
    X = transform_features(bundle["encoder"], df_features)
    pred_log = bundle["model"].predict(X)
    return np.clip(np.expm1(pred_log), 500.0, None)


def build_catalog(
    df: pd.DataFrame,
    reference_year: int = DEFAULT_REFERENCE_YEAR,
    min_model_count: int = 5,
) -> dict[str, Any]:
    """Extrae el catálogo de marcas, modelos frecuentes, provincias y potencias típicas."""
    effective_min_count = min_model_count if len(df) >= 5_000 else 1
    model_counts = df.groupby(["make", "model"]).size()

    models_by_make: dict[str, list[str]] = {}
    for make in sorted(df["make"].astype(str).unique().tolist()):
        make_counts = model_counts.loc[make] if make in model_counts.index.get_level_values(0) else None
        if make_counts is not None:
            frequent = [str(m) for m, cnt in make_counts.items() if int(cnt) >= effective_min_count]
        else:
            frequent = []
        if frequent:
            models_by_make[make] = sorted(frequent)

    makes = sorted(models_by_make.keys())

    power_by_make_model: dict[str, int] = {}
    grouped = df.groupby(["make", "model"])["power_cv"].median()
    for (make, model), val in grouped.items():
        power_by_make_model[f"{make}__{model}"] = int(round(float(val)))

    provinces = sorted(df["province"].astype(str).unique().tolist())
    return {
        "makes": makes,
        "models_by_make": models_by_make,
        "provinces": provinces,
        "fuels": list(VALID_FUELS),
        "transmissions": list(VALID_TRANSMISSIONS),
        "dgt_labels": list(VALID_DGT_LABELS),
        "year_min": int(df["year"].min()),
        "year_max": max(int(df["year"].max()), reference_year),
        "power_median_by_make_model": power_by_make_model,
    }


def _stratify_bins(y: pd.Series, max_bins: int = 10) -> pd.Series | None:
    if len(y) < 40:
        return None
    try:
        bins = pd.qcut(y, q=min(max_bins, max(2, len(y) // 25)), labels=False, duplicates="drop")
        if bins.nunique() >= 2 and int(bins.value_counts().min()) >= 2:
            return bins
    except ValueError:
        return None
    return None


def train_and_save(
    csv_path: Path | None = None,
    output_model: Path = Path("models/car_price_pipeline.joblib"),
    output_metrics: Path = Path("models/metrics.json"),
    synthetic_samples: int = 20_000,
    reference_year: int = DEFAULT_REFERENCE_YEAR,
    seed: int = 42,
    force_synthetic: bool = False,
    market_inflation_factor: float | None = None,
) -> dict[str, Any]:
    """Entrena el modelo LightGBM, evalúa métricas en test y guarda artefactos."""
    df_raw, dataset_info = load_training_dataset(
        csv_path=csv_path,
        synthetic_samples=synthetic_samples,
        reference_year=reference_year,
        seed=seed,
        force_synthetic=force_synthetic,
        market_inflation_factor=market_inflation_factor,
    )

    training_snapshot_year = int(dataset_info.get("snapshot_year", reference_year))
    X_all_df = build_model_features(df_raw, reference_year=training_snapshot_year)
    y_all = df_raw[TARGET_COLUMN].to_numpy(dtype=np.float64)

    strat_dev = _stratify_bins(pd.Series(y_all))
    idx_all = np.arange(len(df_raw))
    idx_dev, idx_test = train_test_split(
        idx_all,
        test_size=0.20,
        random_state=seed,
        stratify=strat_dev,
    )

    strat_train = _stratify_bins(pd.Series(y_all[idx_dev]))
    idx_train, idx_val = train_test_split(
        idx_dev,
        test_size=0.10,
        random_state=seed,
        stratify=strat_train,
    )

    encoder = OrdinalEncoder(
        handle_unknown="use_encoded_value",
        unknown_value=-1,
        encoded_missing_value=-1,
        dtype=np.float64,
    )
    encoder.fit(X_all_df.iloc[idx_train][CATEGORICAL_FEATURES].astype(str))

    X_train = transform_features(encoder, X_all_df.iloc[idx_train])
    X_val = transform_features(encoder, X_all_df.iloc[idx_val])
    X_test = transform_features(encoder, X_all_df.iloc[idx_test])

    y_train_log = np.log1p(y_all[idx_train])
    y_val_log = np.log1p(y_all[idx_val])
    y_test = y_all[idx_test]

    model = lgb.LGBMRegressor(
        n_estimators=700,
        learning_rate=0.05,
        num_leaves=63,
        min_child_samples=25,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        random_state=seed,
        n_jobs=-1,
        verbose=-1,
    )
    categorical_indices = list(range(len(CATEGORICAL_FEATURES)))
    model.fit(
        X_train,
        y_train_log,
        eval_set=[(X_val, y_val_log)],
        eval_metric="rmse",
        categorical_feature=categorical_indices,
        callbacks=[lgb.early_stopping(50, verbose=False)],
    )

    # Evaluación en conjunto de test intacto (en euros).
    pred_test_log = model.predict(X_test)
    pred_test_eur = np.clip(np.expm1(pred_test_log), 500.0, None)

    mae_eur = float(mean_absolute_error(y_test, pred_test_eur))
    medae_eur = float(median_absolute_error(y_test, pred_test_eur))
    rmse_eur = float(root_mean_squared_error(y_test, pred_test_eur))
    r2 = float(r2_score(y_test, pred_test_eur))
    mape_pct = float(mean_absolute_percentage_error(y_test, pred_test_eur) * 100.0)

    # Verificar que pred_contrib=True (TreeSHAP nativo) funciona para la Fase 3.
    contrib_sample = model.predict(X_test[:1], pred_contrib=True)
    shap_ready = bool(contrib_sample.shape == (1, len(MODEL_FEATURES) + 1))

    # Importancia normalizada por ganancia.
    gain_importances = model.booster_.feature_importance(importance_type="gain").astype(float)
    total_gain = float(gain_importances.sum())
    feature_importance = {
        name: round(float(val / total_gain), 4) if total_gain > 0 else 0.0
        for name, val in sorted(
            zip(MODEL_FEATURES, gain_importances),
            key=lambda item: item[1],
            reverse=True,
        )
    }

    catalog = build_catalog(df_raw, reference_year=reference_year)
    metrics_payload: dict[str, Any] = {
        "model_type": "LGBMRegressor",
        "target_transform": "log1p",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "reference_year": reference_year,
        "training_snapshot_year": training_snapshot_year,
        "dataset": dataset_info,
        "splits": {
            "train_rows": int(len(idx_train)),
            "val_rows": int(len(idx_val)),
            "test_rows": int(len(idx_test)),
        },
        "metrics": {
            "mae_eur": round(mae_eur, 2),
            "median_ae_eur": round(medae_eur, 2),
            "rmse_eur": round(rmse_eur, 2),
            "r2": round(r2, 4),
            "mape_pct": round(mape_pct, 2),
        },
        "best_iteration": int(model.best_iteration_ or model.n_estimators),
        "shap_ready": shap_ready,
        "feature_importance": feature_importance,
    }

    bundle: dict[str, Any] = {
        "model": model,
        "encoder": encoder,
        "categorical_features": CATEGORICAL_FEATURES,
        "numeric_features": NUMERIC_FEATURES,
        "model_features": MODEL_FEATURES,
        "reference_year": reference_year,
        "training_snapshot_year": training_snapshot_year,
        "catalog": catalog,
        "metrics": metrics_payload,
    }

    output_model.parent.mkdir(parents=True, exist_ok=True)
    output_metrics.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(bundle, output_model, compress=3)
    output_metrics.write_text(
        json.dumps(metrics_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return metrics_payload


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Entrena el modelo LightGBM de CalCar.")
    parser.add_argument("--csv", type=Path, default=None, help="Ruta opcional a CSV de Kaggle.")
    parser.add_argument(
        "--output-model",
        type=Path,
        default=Path("models/car_price_pipeline.joblib"),
        help="Ruta de salida para el artefacto .joblib.",
    )
    parser.add_argument(
        "--output-metrics",
        type=Path,
        default=Path("models/metrics.json"),
        help="Ruta de salida para el JSON de métricas.",
    )
    parser.add_argument(
        "--synthetic-samples",
        type=int,
        default=20_000,
        help="Número de filas si se entrena con el dataset sintético.",
    )
    parser.add_argument("--seed", type=int, default=42, help="Semilla aleatoria.")
    parser.add_argument(
        "--force-synthetic",
        action="store_true",
        help="Ignora CSVs en data/raw/ y entrena con el dataset sintético.",
    )
    parser.add_argument(
        "--market-inflation",
        type=float,
        default=None,
        help="Factor manual de actualización de precios (por defecto se ajusta automáticamente).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    cli_args = _parse_args()
    result = train_and_save(
        csv_path=cli_args.csv,
        output_model=cli_args.output_model,
        output_metrics=cli_args.output_metrics,
        synthetic_samples=cli_args.synthetic_samples,
        seed=cli_args.seed,
        force_synthetic=cli_args.force_synthetic,
        market_inflation_factor=cli_args.market_inflation,
    )
    print(json.dumps(result["metrics"], indent=2, ensure_ascii=False))
    print(f"Fuente: {result['dataset']['source']} ({result['dataset']['clean_rows']} filas)")
