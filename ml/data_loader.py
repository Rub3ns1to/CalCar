"""Cargador unificado de datasets (CSV real de Kaggle o generador sintético)."""

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.services.dgt import calculate_dgt_label
from ml.schema import (
    COLUMN_ALIASES,
    DEFAULT_REFERENCE_YEAR,
    RAW_COLUMNS,
    normalize_column_key,
    normalize_dgt_label,
    normalize_make,
    normalize_model,
    normalize_province,
    normalize_raw_fuel,
    normalize_raw_transmission,
    strip_accents,
)
from ml.synthetic_data import generate_synthetic_dataset

_KW_TO_CV = 1.35962
_YEAR_RE = re.compile(r"(19\d{2}|20\d{2})")
_NUMBER_RE = re.compile(r"-?\d+(?:[.,]\d+)*")


def find_raw_csv(raw_dir: Path = Path("data/raw")) -> Path | None:
    """Busca archivos CSV en `data/raw/` y devuelve el de mayor tamaño si existe."""
    if not raw_dir.exists() or not raw_dir.is_dir():
        return None
    csv_files = [p for p in raw_dir.glob("*.csv") if p.is_file()]
    if not csv_files:
        return None
    return max(csv_files, key=lambda p: p.stat().st_size)


def parse_numeric_value(val: Any, assume_kw: bool = False) -> float | None:
    """Extrae un número limpio manejando moneda, unidades y separadores europeos."""
    if val is None or pd.isna(val):
        return None
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        num = float(val)
        return num * _KW_TO_CV if assume_kw else num

    text = str(val).strip()
    if not text:
        return None

    is_kw = assume_kw or ("kw" in text.lower())
    match = _NUMBER_RE.search(text)
    if not match:
        return None

    token = match.group(0)
    if "." in token and "," in token:
        if token.rfind(",") > token.rfind("."):
            cleaned = token.replace(".", "").replace(",", ".")
        else:
            cleaned = token.replace(",", "")
    elif "." in token:
        parts = token.split(".")
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
            cleaned = token.replace(".", "")
        else:
            cleaned = token
    elif "," in token:
        parts = token.split(",")
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
            cleaned = token.replace(",", "")
        else:
            cleaned = token.replace(",", ".")
    else:
        cleaned = token

    try:
        num = float(cleaned)
    except ValueError:
        return None
    return num * _KW_TO_CV if is_kw else num


def _parse_year_value(val: Any) -> int | None:
    if val is None or pd.isna(val):
        return None
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        y = int(round(val))
        return y if 1950 <= y <= 2035 else None
    match = _YEAR_RE.search(str(val))
    if not match:
        return None
    return int(match.group(1))


def _parse_is_professional(val: Any) -> bool | None:
    if val is None or pd.isna(val):
        return None
    if isinstance(val, bool):
        return val
    key = strip_accents(str(val)).strip().lower()
    if key in {"true", "1", "yes", "si", "professional", "profesional", "dealer", "concesionario", "compraventa"}:
        return True
    if key in {"false", "0", "no", "particular", "private", "individual"}:
        return False
    return None


def _strip_make_prefix(make: str, model: str) -> str:
    if not make or not model:
        return model
    make_low = make.lower()
    model_low = model.lower()
    prefix = f"{make_low} "
    if model_low.startswith(prefix) and len(model) > len(prefix):
        return normalize_model(model[len(prefix) :])
    return model


def _read_csv_flexible(csv_path: Path) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            with csv_path.open("r", encoding=encoding, errors="strict") as handle:
                sample = handle.read(4096)
            sep = ","
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
                sep = dialect.delimiter
            except csv.Error:
                sep = ";" if sample.count(";") > sample.count(",") else ","
            return pd.read_csv(csv_path, encoding=encoding, sep=sep, low_memory=False)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
    raise ValueError(f"No se pudo leer el CSV '{csv_path}': {last_error}")


def _map_csv_columns(columns: list[str]) -> dict[str, str]:
    normalized_cols = {normalize_column_key(col): col for col in columns}
    mapped: dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalized_cols:
                mapped[canonical] = normalized_cols[alias]
                break
    return mapped


def load_and_clean_csv(
    csv_path: Path,
    reference_year: int = DEFAULT_REFERENCE_YEAR,
    market_inflation_factor: float | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Carga un CSV externo, normaliza columnas, deduplica y calibra precios P2P."""
    if not csv_path.exists():
        raise FileNotFoundError(f"No existe el archivo CSV: {csv_path}")

    raw_df = _read_csv_flexible(csv_path)
    raw_rows = int(len(raw_df))
    mapped = _map_csv_columns(list(raw_df.columns))

    missing_required: list[str] = []
    for req in ("make", "model", "km", "fuel", "price_eur"):
        if req not in mapped:
            missing_required.append(req)
    if "year" not in mapped and "age" not in mapped:
        missing_required.append("year (o age)")

    if missing_required:
        raise ValueError(
            "El CSV no contiene las columnas mínimas requeridas: "
            f"{missing_required}. Columnas detectadas en el archivo: {list(raw_df.columns)}"
        )

    work = raw_df.copy()

    # Si el CSV es multipaís, filtramos a registros de España si existen.
    country_filtered = False
    if "country" in mapped:
        c_col = mapped["country"]
        norm_country = work[c_col].astype(str).map(lambda x: strip_accents(x).strip().lower())
        spain_mask = norm_country.isin({"spain", "espana", "es", "esp"})
        if spain_mask.any():
            work = work.loc[spain_mask].copy()
            country_filtered = True

    seller_type_summary: dict[str, int] = {}
    if "seller_type" in mapped:
        s_col = mapped["seller_type"]
        counts = work[s_col].fillna("Desconocido").astype(str).value_counts().head(6)
        seller_type_summary = {str(k): int(v) for k, v in counts.items()}

    # Determinar el año real del snapshot para calcular correctamente car_age en entrenamiento.
    snapshot_year: int | None = None
    if "publish_date" in mapped:
        pub_years = pd.to_datetime(work[mapped["publish_date"]], errors="coerce").dt.year.dropna()
        if not pub_years.empty:
            p95_year = int(round(float(np.percentile(pub_years, 95))))
            snapshot_year = max(2000, min(p95_year, reference_year))

    out = pd.DataFrame(index=work.index)
    out["make"] = work[mapped["make"]].map(normalize_make)
    out["model"] = work[mapped["model"]].map(normalize_model)

    if normalize_column_key(mapped["model"]) == "name":
        out["model"] = [
            _strip_make_prefix(mk, md) for mk, md in zip(out["make"], out["model"])
        ]

    if "year" in mapped:
        out["year"] = work[mapped["year"]].map(_parse_year_value)
    else:
        ages = work[mapped["age"]].map(parse_numeric_value)
        base_y = snapshot_year or reference_year
        out["year"] = ages.map(
            lambda a: int(round(base_y - a)) if a is not None and 0 <= a <= 40 else None
        )

    if snapshot_year is None:
        valid_years = out["year"].dropna()
        snapshot_year = (
            min(int(valid_years.max()), reference_year) if not valid_years.empty else reference_year
        )

    out["km"] = work[mapped["km"]].map(parse_numeric_value)
    out["fuel"] = work[mapped["fuel"]].map(normalize_raw_fuel)
    out["price_eur"] = work[mapped["price_eur"]].map(parse_numeric_value)

    if "transmission" in mapped:
        out["transmission"] = work[mapped["transmission"]].map(normalize_raw_transmission)
    else:
        out["transmission"] = None

    if "power_cv" in mapped:
        p_col = mapped["power_cv"]
        col_is_kw = "kw" in normalize_column_key(p_col)
        out["power_cv"] = work[p_col].map(lambda v: parse_numeric_value(v, assume_kw=col_is_kw))
    else:
        out["power_cv"] = np.nan

    if "province" in mapped:
        out["province"] = work[mapped["province"]].map(normalize_province)
    else:
        out["province"] = "Otras"

    if "dgt_label" in mapped:
        out["dgt_label"] = work[mapped["dgt_label"]].map(normalize_dgt_label)
    else:
        out["dgt_label"] = None

    if "seller_type" in mapped:
        out["_is_prof"] = work[mapped["seller_type"]].map(_parse_is_professional)
    else:
        out["_is_prof"] = None

    # Limpieza básica de campos esenciales y rangos realistas.
    out = out.dropna(subset=["year", "km", "fuel", "price_eur"]).copy()
    out = out[(out["make"] != "") & (out["model"] != "")].copy()

    out["year"] = out["year"].astype(int)
    out["km"] = out["km"].round().astype(int)
    out["price_eur"] = out["price_eur"].astype(float)

    out = out[
        (out["price_eur"] >= 1_000.0)
        & (out["price_eur"] <= 150_000.0)
        & (out["year"] >= 1995)
        & (out["year"] <= snapshot_year)
        & (out["km"] >= 0)
        & (out["km"] <= 500_000)
    ].copy()

    # Imputación inteligente de potencia (mediana marca+modelo -> marca -> global 115 CV).
    valid_power = out["power_cv"].where((out["power_cv"] >= 45) & (out["power_cv"] <= 650))
    out["power_cv"] = valid_power
    if out["power_cv"].isna().any():
        mm_median = out.groupby(["make", "model"])["power_cv"].transform("median")
        make_median = out.groupby("make")["power_cv"].transform("median")
        global_median = float(out["power_cv"].median()) if out["power_cv"].notna().any() else 115.0
        if np.isnan(global_median):
            global_median = 115.0
        out["power_cv"] = (
            out["power_cv"].fillna(mm_median).fillna(make_median).fillna(global_median)
        )
    out["power_cv"] = out["power_cv"].round().astype(int)
    out = out[(out["power_cv"] >= 45) & (out["power_cv"] <= 650)].copy()

    # Imputación de transmisión si falta en alguna fila.
    missing_trans = out["transmission"].isna()
    if missing_trans.any():
        inferred_trans = np.where(
            out.loc[missing_trans, "fuel"].isin(["Eléctrico", "Híbrido"]),
            "Automático",
            "Manual",
        )
        out.loc[missing_trans, "transmission"] = inferred_trans

    # Deduplicación automática tras normalizar columnas.
    before_dedup = len(out)
    out = out.drop_duplicates(
        subset=["make", "model", "year", "km", "power_cv", "price_eur", "province"]
    ).copy()
    duplicates_removed = int(before_dedup - len(out))

    # Cálculo automático de etiqueta DGT cuando falta o viene vacía.
    missing_dgt = out["dgt_label"].isna()
    dgt_auto_computed = int(missing_dgt.sum())
    if dgt_auto_computed > 0:
        out.loc[missing_dgt, "dgt_label"] = [
            calculate_dgt_label(int(y), str(f))
            for y, f in zip(out.loc[missing_dgt, "year"], out.loc[missing_dgt, "fuel"])
        ]

    clean_rows = int(len(out))
    if clean_rows < 50:
        raise ValueError(
            f"Tras limpiar '{csv_path.name}' solo quedaron {clean_rows} filas válidas (mínimo 50)."
        )

    price_median_raw_eur = round(float(out["price_eur"].median()), 2)

    # Calibración empírica de anuncios profesionales -> equivalente particular (P2P).
    p2p_dealer_ratio: float | None = None
    prof_series = out["_is_prof"]
    if prof_series.notna().any() and (prof_series == False).any() and (prof_series == True).any():  # noqa: E712
        matched = (
            out.dropna(subset=["_is_prof"])
            .groupby(["make", "model", "year", "_is_prof"])["price_eur"]
            .median()
            .unstack("_is_prof")
        )
        if False in matched.columns and True in matched.columns:
            matched = matched.dropna(subset=[False, True])
            if len(matched) >= 30:
                raw_ratio = float((matched[False] / matched[True]).median())
                p2p_dealer_ratio = round(float(np.clip(raw_ratio, 0.90, 1.00)), 4)
            else:
                p2p_dealer_ratio = 0.96
            prof_mask = out["_is_prof"] == True  # noqa: E712
            out.loc[prof_mask, "price_eur"] = out.loc[prof_mask, "price_eur"] * p2p_dealer_ratio

    # Ajuste macroeconómico de mercado snapshot_year -> reference_year (2026).
    if market_inflation_factor is None:
        if snapshot_year < reference_year:
            applied_inflation = round(min(1.12, 1.0 + 0.02 * (reference_year - snapshot_year)), 4)
        else:
            applied_inflation = 1.0
    else:
        applied_inflation = float(market_inflation_factor)

    out["price_eur"] = (out["price_eur"] * applied_inflation).round(2).clip(1_000.0, 150_000.0)
    out = out.reset_index(drop=True)[RAW_COLUMNS]

    report: dict[str, Any] = {
        "source": "kaggle_csv",
        "source_file": str(csv_path.as_posix()),
        "raw_rows": raw_rows,
        "clean_rows": clean_rows,
        "dropped_rows": raw_rows - clean_rows,
        "duplicates_removed": duplicates_removed,
        "snapshot_year": int(snapshot_year),
        "p2p_dealer_ratio": p2p_dealer_ratio,
        "market_inflation_factor": applied_inflation,
        "country_filtered_to_spain": country_filtered,
        "mapped_columns": mapped,
        "dgt_auto_computed": dgt_auto_computed,
        "unique_makes": int(out["make"].nunique()),
        "unique_models": int(out["model"].nunique()),
        "year_min": int(out["year"].min()),
        "year_max": int(out["year"].max()),
        "price_median_raw_eur": price_median_raw_eur,
        "price_median_eur": round(float(out["price_eur"].median()), 2),
        "seller_type_summary": seller_type_summary,
    }
    return out, report


def load_training_dataset(
    csv_path: Path | None = None,
    raw_dir: Path = Path("data/raw"),
    processed_dir: Path = Path("data/processed"),
    synthetic_samples: int = 20_000,
    reference_year: int = DEFAULT_REFERENCE_YEAR,
    seed: int = 42,
    force_synthetic: bool = False,
    market_inflation_factor: float | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Carga el CSV real si existe en `data/raw/` o genera el dataset sintético."""
    selected_csv = csv_path if csv_path is not None else (None if force_synthetic else find_raw_csv(raw_dir))

    if selected_csv is not None and not force_synthetic:
        return load_and_clean_csv(
            selected_csv,
            reference_year=reference_year,
            market_inflation_factor=market_inflation_factor,
        )

    df_synth = generate_synthetic_dataset(
        n_samples=synthetic_samples,
        reference_year=reference_year,
        seed=seed,
    )
    processed_dir.mkdir(parents=True, exist_ok=True)
    processed_file = processed_dir / "synthetic_spain_cars.csv"
    df_synth.to_csv(processed_file, index=False, encoding="utf-8")

    info: dict[str, Any] = {
        "source": "synthetic_spain_market",
        "source_file": str(processed_file.as_posix()),
        "raw_rows": int(len(df_synth)),
        "clean_rows": int(len(df_synth)),
        "dropped_rows": 0,
        "duplicates_removed": 0,
        "snapshot_year": int(reference_year),
        "p2p_dealer_ratio": None,
        "market_inflation_factor": 1.0,
        "dgt_auto_computed": int(len(df_synth)),
        "unique_makes": int(df_synth["make"].nunique()),
        "unique_models": int(df_synth["model"].nunique()),
        "year_min": int(df_synth["year"].min()),
        "year_max": int(df_synth["year"].max()),
        "price_median_raw_eur": round(float(df_synth["price_eur"].median()), 2),
        "price_median_eur": round(float(df_synth["price_eur"].median()), 2),
    }
    return df_synth, info


def inspect_csv_file(csv_path: Path, reference_year: int = DEFAULT_REFERENCE_YEAR) -> dict[str, Any]:
    """Diagnostica compatibilidad y calidad de un CSV colocado en `data/raw/`."""
    _, report = load_and_clean_csv(csv_path, reference_year=reference_year)
    return report


def _main() -> None:
    parser = argparse.ArgumentParser(description="Inspección de CSV para CalCar")
    parser.add_argument(
        "--inspect",
        type=Path,
        nargs="?",
        const=Path("data/raw"),
        help="Ruta a un archivo CSV o carpeta data/raw para diagnosticar compatibilidad",
    )
    args = parser.parse_args()

    target = args.inspect
    if target is None:
        target = find_raw_csv()
        if target is None:
            print("No se encontró ningún CSV en data/raw/.")
            return
    elif target.is_dir():
        found = find_raw_csv(target)
        if found is None:
            print(f"No se encontró ningún CSV en {target}.")
            return
        target = found

    report = inspect_csv_file(target)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    _main()
