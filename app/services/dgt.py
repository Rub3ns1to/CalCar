"""Reglas oficiales de distintivo ambiental de la DGT (España)."""

import unicodedata
from typing import Literal

FuelType = Literal["Gasolina", "Diésel", "Híbrido", "Eléctrico"]
DGTLabel = Literal["0", "ECO", "C", "B", "Sin etiqueta"]

VALID_FUELS: tuple[FuelType, ...] = ("Gasolina", "Diésel", "Híbrido", "Eléctrico")
VALID_DGT_LABELS: tuple[DGTLabel, ...] = ("0", "ECO", "C", "B", "Sin etiqueta")

_FUEL_CANONICAL_MAP: dict[str, FuelType] = {
    "gasolina": "Gasolina",
    "diesel": "Diésel",
    "hibrido": "Híbrido",
    "electrico": "Eléctrico",
}

_DGT_METADATA: dict[DGTLabel, dict[str, str]] = {
    "0": {
        "badge_name": "Etiqueta 0 Emisiones",
        "color": "azul",
        "description": "Vehículos eléctricos puros (BEV) o de autonomía extendida/enchufables con >= 40 km eléctricos.",
    },
    "ECO": {
        "badge_name": "Etiqueta ECO",
        "color": "verde-azul",
        "description": "Vehículos híbridos autorrecargables, microhíbridos y bifuel GNC/GLP.",
    },
    "C": {
        "badge_name": "Etiqueta C",
        "color": "verde",
        "description": "Turismos gasolina matriculados desde 2006 y diésel desde 2014.",
    },
    "B": {
        "badge_name": "Etiqueta B",
        "color": "amarillo",
        "description": "Turismos gasolina matriculados entre 2000 y 2005, y diésel entre 2006 y 2013.",
    },
    "Sin etiqueta": {
        "badge_name": "Sin distintivo DGT",
        "color": "gris",
        "description": "Turismos anteriores a la normativa Euro mínima exigida para distintivo ambiental.",
    },
}


def _strip_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_fuel(fuel: str) -> FuelType:
    """Normaliza el nombre del combustible aceptando variantes sin tildes o mayúsculas."""
    if not isinstance(fuel, str) or not fuel.strip():
        raise ValueError("El tipo de combustible no puede estar vacío.")

    key = _strip_accents(fuel).strip().lower()
    if key not in _FUEL_CANONICAL_MAP:
        allowed = ", ".join(VALID_FUELS)
        raise ValueError(f"Combustible no válido: '{fuel}'. Valores permitidos: {allowed}.")
    return _FUEL_CANONICAL_MAP[key]


def calculate_dgt_label(year: int, fuel: str) -> DGTLabel:
    """Calcula la etiqueta ambiental de la DGT según año de matriculación y combustible."""
    if isinstance(year, bool) or not isinstance(year, int) or year < 1950 or year > 2035:
        raise ValueError("El año de matriculación debe estar entre 1950 y 2035.")

    canonical_fuel = normalize_fuel(fuel)

    if canonical_fuel == "Eléctrico":
        return "0"
    if canonical_fuel == "Híbrido":
        return "ECO"
    if canonical_fuel == "Gasolina":
        if year >= 2006:
            return "C"
        if year >= 2000:
            return "B"
        return "Sin etiqueta"

    # Diésel
    if year >= 2014:
        return "C"
    if year >= 2006:
        return "B"
    return "Sin etiqueta"


def get_dgt_metadata(label: DGTLabel) -> dict[str, str]:
    """Devuelve metadatos descriptivos y de color para una etiqueta DGT."""
    if label not in _DGT_METADATA:
        raise ValueError(f"Etiqueta DGT no válida: '{label}'.")
    return dict(_DGT_METADATA[label])
