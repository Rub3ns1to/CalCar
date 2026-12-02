"""Esquema canónico, alias de Kaggle y feature engineering para CalCar."""

import unicodedata
from typing import Any, Literal

import pandas as pd

from app.services.dgt import VALID_DGT_LABELS, DGTLabel, FuelType

CATEGORICAL_FEATURES: list[str] = [
    "make",
    "model",
    "make_model",
    "fuel",
    "transmission",
    "dgt_label",
    "province",
]

NUMERIC_FEATURES: list[str] = [
    "car_age",
    "km",
    "km_per_year",
    "power_cv",
]

MODEL_FEATURES: list[str] = CATEGORICAL_FEATURES + NUMERIC_FEATURES

RAW_COLUMNS: list[str] = [
    "make",
    "model",
    "year",
    "km",
    "fuel",
    "transmission",
    "power_cv",
    "dgt_label",
    "province",
    "price_eur",
]

TARGET_COLUMN = "price_eur"
DEFAULT_REFERENCE_YEAR = 2026

TransmissionType = Literal["Manual", "Automático"]
VALID_TRANSMISSIONS: tuple[TransmissionType, ...] = ("Manual", "Automático")

SPANISH_PROVINCES: tuple[str, ...] = (
    "Álava",
    "Albacete",
    "Alicante",
    "Almería",
    "Asturias",
    "Ávila",
    "Badajoz",
    "Baleares",
    "Barcelona",
    "Burgos",
    "Cáceres",
    "Cádiz",
    "Cantabria",
    "Castellón",
    "Ceuta",
    "Ciudad Real",
    "Córdoba",
    "Cuenca",
    "Girona",
    "Granada",
    "Guadalajara",
    "Guipúzcoa",
    "Huelva",
    "Huesca",
    "Jaén",
    "La Coruña",
    "La Rioja",
    "Las Palmas",
    "León",
    "Lleida",
    "Lugo",
    "Madrid",
    "Málaga",
    "Melilla",
    "Murcia",
    "Navarra",
    "Ourense",
    "Palencia",
    "Pontevedra",
    "Salamanca",
    "Santa Cruz de Tenerife",
    "Segovia",
    "Sevilla",
    "Soria",
    "Tarragona",
    "Teruel",
    "Toledo",
    "Valencia",
    "Valladolid",
    "Vizcaya",
    "Zamora",
    "Zaragoza",
)

# Alias normalizados (en minúsculas y sin tildes) para auto-mapear CSVs de Kaggle.
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "make": ("make", "brand", "marca", "manufacturer", "fabricante"),
    "model": ("model", "modelo", "model_name", "name"),
    "year": (
        "year",
        "anio",
        "ano",
        "registration_year",
        "reg_year",
        "first_registration",
        "registration_date",
        "fecha_matriculacion",
        "matriculacion",
    ),
    "age": ("age", "antiguedad", "car_age"),
    "km": ("km", "kms", "kilometers", "kilometros", "mileage", "mileagekm", "mileage_km", "odometer"),
    "fuel": ("fuel", "fuel_type", "fuel type", "combustible", "engine_type", "engine type"),
    "transmission": (
        "transmission",
        "shift",
        "gear",
        "gearbox",
        "cambio",
        "transmision",
        "gear_type",
    ),
    "power_cv": ("power_cv", "power", "cv", "hp", "horsepower", "potencia", "power_hp", "power_kw", "kw"),
    "dgt_label": ("dgt_label", "etiqueta", "etiqueta_dgt", "dgt", "environmental_label", "sticker"),
    "province": ("province", "provincia", "location", "city", "region", "ciudad"),
    "price_eur": ("price_eur", "price", "precio", "precio_eur", "price_cash", "selling_price"),
    "publish_date": ("publish_date", "insert_date", "fecha_publicacion"),
    "country": ("country", "pais"),
    "seller_type": (
        "is_professional",
        "seller_type",
        "sellertype",
        "sale_type",
        "sale type",
        "dealer",
        "vendedor",
    ),
}

_ACRONYM_MAKES: dict[str, str] = {
    "bmw": "BMW",
    "seat": "SEAT",
    "mg": "MG",
    "vw": "Volkswagen",
    "volkswagen": "Volkswagen",
    "mercedes": "Mercedes-Benz",
    "mercedes-benz": "Mercedes-Benz",
    "mercedes benz": "Mercedes-Benz",
    "citroen": "Citroën",
    "skoda": "Skoda",
    "škoda": "Skoda",
    "cupra": "Cupra",
}


def strip_accents(value: str) -> str:
    """Elimina signos diacríticos manteniendo el texto base en ASCII/Unicode legible."""
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_column_key(name: str) -> str:
    """Normaliza el nombre de una columna para buscar coincidencias con alias."""
    cleaned = strip_accents(str(name)).strip().lower()
    cleaned = cleaned.replace("-", "_").replace("/", "_")
    return " ".join(cleaned.split())


_PROVINCE_LOOKUP: dict[str, str] = {
    strip_accents(prov).lower(): prov for prov in SPANISH_PROVINCES
}
_PROVINCE_LOOKUP.update(
    {
        "alava": "Álava",
        "araba": "Álava",
        "araba/alava": "Álava",
        "illes balears": "Baleares",
        "islas baleares": "Baleares",
        "palma de mallorca": "Baleares",
        "mallorca": "Baleares",
        "a coruna": "La Coruña",
        "coruna": "La Coruña",
        "gipuzkoa": "Guipúzcoa",
        "bizkaia": "Vizcaya",
        "orense": "Ourense",
        "lerida": "Lleida",
        "gerona": "Girona",
        "alicante/alacant": "Alicante",
        "valencia/valencia": "Valencia",
        "castellon/castello": "Castellón",
        "castello": "Castellón",
        "tenerife": "Santa Cruz de Tenerife",
        "las palmas de gran canaria": "Las Palmas",
        "gran canaria": "Las Palmas",
        "sevilla": "Sevilla",
        "seville": "Sevilla",
        "vitoria": "Álava",
        "bilbao": "Vizcaya",
        "san sebastian": "Guipúzcoa",
        "donostia": "Guipúzcoa",
        "oviedo": "Asturias",
        "gijon": "Asturias",
        "pamplona": "Navarra",
        "logrono": "La Rioja",
        "santander": "Cantabria",
        "vigo": "Pontevedra",
    }
)


def normalize_make(value: Any) -> str:
    """Normaliza el nombre de la marca preservando acrónimos habituales."""
    if value is None or pd.isna(value):
        return ""
    raw = str(value).strip()
    if not raw:
        return ""
    key = strip_accents(raw).lower()
    if key in _ACRONYM_MAKES:
        return _ACRONYM_MAKES[key]
    return raw.title()


def normalize_model(value: Any) -> str:
    """Normaliza el nombre del modelo eliminando espacios repetidos."""
    if value is None or pd.isna(value):
        return ""
    raw = " ".join(str(value).strip().split())
    if not raw:
        return ""
    if raw.isupper() and len(raw) <= 5:
        return raw
    return raw[0].upper() + raw[1:] if len(raw) > 1 else raw.upper()


def normalize_province(value: Any) -> str:
    """Normaliza nombres de provincias españolas y cooficiales."""
    if value is None or pd.isna(value):
        return "Otras"
    raw = " ".join(str(value).strip().split())
    if not raw or raw.lower() in {"nan", "none", "null", "unknown", "desconocida"}:
        return "Otras"
    key = strip_accents(raw).lower()
    if key in _PROVINCE_LOOKUP:
        return _PROVINCE_LOOKUP[key]
    for alias_key, canonical in _PROVINCE_LOOKUP.items():
        if alias_key in key:
            return canonical
    return raw.title()


def normalize_raw_fuel(value: Any) -> FuelType | None:
    """Mapea variantes de combustible (español/inglés) a las 4 categorías canónicas."""
    if value is None or pd.isna(value):
        return None
    key = strip_accents(str(value)).strip().lower()
    if not key:
        return None

    if any(tok in key for tok in ("hibrid", "hybrid", "phev", "mhev", "hev", "electrico/gasolina", "gasolina/electrico", "diesel/electrico", "gas/electric")):
        return "Híbrido"
    if any(tok in key for tok in ("electr", "bev", "ev")):
        return "Eléctrico"
    if any(tok in key for tok in ("diesel", "gasoil", "gasoleo", "tdi", "hdi", "dci")):
        return "Diésel"
    if any(tok in key for tok in ("gasolin", "petrol", "benzin", "tsi", "tfsi", "glp", "gnc", "lpg", "cng")):
        return "Gasolina"
    return None


def normalize_raw_transmission(value: Any) -> TransmissionType | None:
    """Mapea variantes de caja de cambios a Manual o Automático."""
    if value is None or pd.isna(value):
        return None
    key = strip_accents(str(value)).strip().lower()
    if not key:
        return None

    if any(tok in key for tok in ("auto", "dsg", "cvt", "tiptronic", "s-tronic", "stronic", "secuencial", "semi", "pdk", "eat")):
        return "Automático"
    if "manual" in key or key in {"m", "man"}:
        return "Manual"
    return None


def normalize_dgt_label(value: Any) -> DGTLabel | None:
    """Normaliza etiquetas DGT ya presentes en un CSV."""
    if value is None or pd.isna(value):
        return None
    key = strip_accents(str(value)).strip().upper()
    if not key:
        return None
    if key in {"0", "CERO", "0 EMISIONES", "ETIQUETA 0"}:
        return "0"
    if "ECO" in key:
        return "ECO"
    if key in {"C", "ETIQUETA C"}:
        return "C"
    if key in {"B", "ETIQUETA B"}:
        return "B"
    if any(tok in key for tok in ("SIN", "NONE", "NO", "A")):
        return "Sin etiqueta"
    if key in VALID_DGT_LABELS:
        return key  # type: ignore[return-value]
    return None


def build_model_features(df: pd.DataFrame, reference_year: int = DEFAULT_REFERENCE_YEAR) -> pd.DataFrame:
    """Construye las columnas exactas de entrada para el modelo LightGBM."""
    features = pd.DataFrame(index=df.index)
    features["make"] = df["make"].astype(str)
    features["model"] = df["model"].astype(str)
    features["make_model"] = features["make"] + "__" + features["model"]
    features["fuel"] = df["fuel"].astype(str)
    features["transmission"] = df["transmission"].astype(str)
    features["dgt_label"] = df["dgt_label"].astype(str)
    features["province"] = df["province"].astype(str)

    year_num = pd.to_numeric(df["year"], errors="coerce")
    km_num = pd.to_numeric(df["km"], errors="coerce")
    power_num = pd.to_numeric(df["power_cv"], errors="coerce")

    if "snapshot_year" in df.columns:
        ref_series = pd.to_numeric(df["snapshot_year"], errors="coerce").fillna(reference_year)
    else:
        ref_series = pd.Series(reference_year, index=df.index, dtype=float)

    car_age = (ref_series - year_num).clip(lower=0)
    features["car_age"] = car_age.astype(float)
    features["km"] = km_num.astype(float)
    features["km_per_year"] = (km_num / car_age.clip(lower=1)).astype(float)
    features["power_cv"] = power_num.astype(float)

    return features[MODEL_FEATURES]
