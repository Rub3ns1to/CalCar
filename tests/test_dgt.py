"""Tests unitarios de normativa de etiquetas ambientales DGT."""

import pytest

from app.services.dgt import calculate_dgt_label, get_dgt_metadata, normalize_fuel


@pytest.mark.parametrize(
    ("year", "fuel", "expected"),
    [
        (2024, "Eléctrico", "0"),
        (2015, "Eléctrico", "0"),
        (2022, "Híbrido", "ECO"),
        (2018, "Híbrido", "ECO"),
        (1999, "Gasolina", "Sin etiqueta"),
        (2000, "Gasolina", "B"),
        (2005, "Gasolina", "B"),
        (2006, "Gasolina", "C"),
        (2024, "Gasolina", "C"),
        (2005, "Diésel", "Sin etiqueta"),
        (2006, "Diésel", "B"),
        (2013, "Diésel", "B"),
        (2014, "Diésel", "C"),
        (2023, "Diésel", "C"),
    ],
)
def test_calculate_dgt_label_boundaries(year: int, fuel: str, expected: str) -> None:
    assert calculate_dgt_label(year=year, fuel=fuel) == expected


@pytest.mark.parametrize(
    ("raw_fuel", "expected"),
    [
        ("diesel", "Diésel"),
        (" DIÉSEL ", "Diésel"),
        ("hibrido", "Híbrido"),
        ("HÍBRIDO", "Híbrido"),
        ("electrico", "Eléctrico"),
        ("GaSoLiNa", "Gasolina"),
    ],
)
def test_normalize_fuel_variants(raw_fuel: str, expected: str) -> None:
    assert normalize_fuel(raw_fuel) == expected


def test_calculate_dgt_label_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError):
        calculate_dgt_label(year=1949, fuel="Gasolina")
    with pytest.raises(ValueError):
        calculate_dgt_label(year=2036, fuel="Gasolina")
    with pytest.raises(ValueError):
        calculate_dgt_label(year=True, fuel="Gasolina")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        calculate_dgt_label(year=2020, fuel="Hidrógeno")
    with pytest.raises(ValueError):
        normalize_fuel("   ")


def test_get_dgt_metadata() -> None:
    meta = get_dgt_metadata("ECO")
    assert meta["badge_name"] == "Etiqueta ECO"
    assert meta["color"] == "verde-azul"
    assert "híbridos" in meta["description"].lower()
