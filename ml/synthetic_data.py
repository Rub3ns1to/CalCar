"""Generador de dataset sintético realista del mercado español de segunda mano."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.services.dgt import calculate_dgt_label
from ml.schema import DEFAULT_REFERENCE_YEAR, RAW_COLUMNS, SPANISH_PROVINCES


@dataclass(frozen=True)
class CarModelSpec:
    """Especificación de mercado de un modelo concreto en España."""

    make: str
    model: str
    base_price: int
    retention: float
    min_year: int
    max_year: int
    fuels: dict[str, float]
    power_min: int
    power_max: int
    auto_prob: float
    popularity: float = 1.0


CAR_CATALOG_SPECS: tuple[CarModelSpec, ...] = (
    # SEAT
    CarModelSpec("SEAT", "Ibiza", 19500, 1.02, 2005, 2025, {"Gasolina": 0.65, "Diésel": 0.35}, 75, 150, 0.20, 2.2),
    CarModelSpec("SEAT", "León", 26500, 1.04, 2006, 2025, {"Gasolina": 0.45, "Diésel": 0.40, "Híbrido": 0.15}, 105, 190, 0.35, 2.5),
    CarModelSpec("SEAT", "Arona", 24500, 1.05, 2017, 2025, {"Gasolina": 0.80, "Diésel": 0.20}, 95, 150, 0.38, 1.8),
    CarModelSpec("SEAT", "Ateca", 31500, 1.03, 2016, 2025, {"Gasolina": 0.48, "Diésel": 0.52}, 115, 190, 0.45, 1.6),
    # Volkswagen
    CarModelSpec("Volkswagen", "Polo", 22500, 1.07, 2005, 2025, {"Gasolina": 0.72, "Diésel": 0.28}, 75, 150, 0.28, 1.8),
    CarModelSpec("Volkswagen", "Golf", 31000, 1.10, 2004, 2025, {"Gasolina": 0.45, "Diésel": 0.40, "Híbrido": 0.15}, 105, 245, 0.45, 2.6),
    CarModelSpec("Volkswagen", "T-Roc", 30500, 1.08, 2018, 2025, {"Gasolina": 0.72, "Diésel": 0.28}, 110, 190, 0.50, 1.7),
    CarModelSpec("Volkswagen", "Tiguan", 38500, 1.08, 2009, 2025, {"Gasolina": 0.35, "Diésel": 0.55, "Híbrido": 0.10}, 130, 240, 0.62, 1.8),
    CarModelSpec("Volkswagen", "Passat", 37500, 1.01, 2006, 2024, {"Gasolina": 0.20, "Diésel": 0.70, "Híbrido": 0.10}, 120, 200, 0.55, 1.2),
    # Toyota
    CarModelSpec("Toyota", "Yaris", 22500, 1.12, 2007, 2025, {"Gasolina": 0.35, "Híbrido": 0.65}, 70, 130, 0.72, 1.9),
    CarModelSpec("Toyota", "Corolla", 28500, 1.14, 2018, 2025, {"Híbrido": 0.95, "Gasolina": 0.05}, 122, 196, 0.95, 2.3),
    CarModelSpec("Toyota", "C-HR", 31500, 1.14, 2017, 2025, {"Híbrido": 1.0}, 122, 198, 1.00, 2.1),
    CarModelSpec("Toyota", "RAV4", 40500, 1.12, 2010, 2025, {"Híbrido": 0.75, "Diésel": 0.20, "Gasolina": 0.05}, 150, 222, 0.85, 1.5),
    # Peugeot
    CarModelSpec("Peugeot", "208", 21500, 0.97, 2012, 2025, {"Gasolina": 0.58, "Diésel": 0.30, "Eléctrico": 0.12}, 75, 136, 0.30, 1.9),
    CarModelSpec("Peugeot", "308", 27000, 0.97, 2008, 2025, {"Gasolina": 0.42, "Diésel": 0.48, "Híbrido": 0.10}, 92, 180, 0.38, 1.7),
    CarModelSpec("Peugeot", "2008", 27500, 1.00, 2014, 2025, {"Gasolina": 0.55, "Diésel": 0.35, "Eléctrico": 0.10}, 100, 155, 0.42, 1.8),
    CarModelSpec("Peugeot", "3008", 34500, 1.02, 2012, 2025, {"Gasolina": 0.35, "Diésel": 0.50, "Híbrido": 0.15}, 115, 225, 0.55, 1.7),
    # Renault
    CarModelSpec("Renault", "Clio", 20000, 0.96, 2006, 2025, {"Gasolina": 0.55, "Diésel": 0.35, "Híbrido": 0.10}, 75, 145, 0.22, 2.0),
    CarModelSpec("Renault", "Megane", 26000, 0.96, 2007, 2024, {"Gasolina": 0.38, "Diésel": 0.54, "Híbrido": 0.08}, 90, 160, 0.32, 1.7),
    CarModelSpec("Renault", "Captur", 25500, 0.99, 2013, 2025, {"Gasolina": 0.52, "Diésel": 0.32, "Híbrido": 0.16}, 90, 160, 0.38, 1.8),
    CarModelSpec("Renault", "Austral", 34500, 1.01, 2022, 2025, {"Híbrido": 0.85, "Gasolina": 0.15}, 130, 200, 0.82, 0.9),
    # Citroën
    CarModelSpec("Citroën", "C3", 19000, 0.94, 2007, 2025, {"Gasolina": 0.65, "Diésel": 0.35}, 68, 110, 0.18, 1.7),
    CarModelSpec("Citroën", "C4", 25000, 0.94, 2008, 2025, {"Gasolina": 0.45, "Diésel": 0.45, "Eléctrico": 0.10}, 92, 136, 0.32, 1.5),
    CarModelSpec("Citroën", "C5 Aircross", 33000, 0.97, 2019, 2025, {"Gasolina": 0.35, "Diésel": 0.45, "Híbrido": 0.20}, 130, 225, 0.65, 1.2),
    # Ford
    CarModelSpec("Ford", "Fiesta", 20000, 0.96, 2006, 2023, {"Gasolina": 0.68, "Diésel": 0.27, "Híbrido": 0.05}, 75, 155, 0.20, 1.5),
    CarModelSpec("Ford", "Focus", 26500, 0.97, 2007, 2025, {"Gasolina": 0.45, "Diésel": 0.45, "Híbrido": 0.10}, 95, 182, 0.30, 1.8),
    CarModelSpec("Ford", "Puma", 27500, 1.01, 2020, 2025, {"Híbrido": 0.75, "Gasolina": 0.25}, 125, 170, 0.42, 1.3),
    CarModelSpec("Ford", "Kuga", 34500, 0.98, 2011, 2025, {"Diésel": 0.45, "Híbrido": 0.40, "Gasolina": 0.15}, 120, 225, 0.55, 1.4),
    # Hyundai
    CarModelSpec("Hyundai", "i20", 20500, 0.99, 2012, 2025, {"Gasolina": 0.75, "Híbrido": 0.20, "Diésel": 0.05}, 84, 120, 0.26, 1.4),
    CarModelSpec("Hyundai", "i30", 25500, 1.00, 2010, 2025, {"Gasolina": 0.48, "Diésel": 0.37, "Híbrido": 0.15}, 100, 160, 0.35, 1.5),
    CarModelSpec("Hyundai", "Tucson", 34500, 1.05, 2015, 2025, {"Diésel": 0.40, "Híbrido": 0.35, "Gasolina": 0.25}, 115, 230, 0.55, 2.0),
    CarModelSpec("Hyundai", "Kona", 28500, 1.03, 2018, 2025, {"Gasolina": 0.40, "Híbrido": 0.38, "Eléctrico": 0.22}, 120, 204, 0.65, 1.4),
    # Kia
    CarModelSpec("Kia", "Rio", 19500, 0.98, 2011, 2023, {"Gasolina": 0.80, "Diésel": 0.20}, 84, 120, 0.22, 1.2),
    CarModelSpec("Kia", "Ceed", 25500, 0.99, 2012, 2025, {"Gasolina": 0.50, "Diésel": 0.35, "Híbrido": 0.15}, 100, 160, 0.36, 1.3),
    CarModelSpec("Kia", "Sportage", 34500, 1.04, 2012, 2025, {"Diésel": 0.42, "Híbrido": 0.36, "Gasolina": 0.22}, 115, 230, 0.55, 1.8),
    CarModelSpec("Kia", "Niro", 32500, 1.06, 2017, 2025, {"Híbrido": 0.75, "Eléctrico": 0.25}, 141, 204, 1.00, 1.4),
    # Dacia
    CarModelSpec("Dacia", "Sandero", 15500, 1.03, 2010, 2025, {"Gasolina": 0.82, "Diésel": 0.18}, 65, 110, 0.12, 2.2),
    CarModelSpec("Dacia", "Duster", 21500, 1.05, 2012, 2025, {"Diésel": 0.48, "Gasolina": 0.42, "Híbrido": 0.10}, 90, 150, 0.20, 1.8),
    CarModelSpec("Dacia", "Jogger", 20500, 1.02, 2022, 2025, {"Gasolina": 0.70, "Híbrido": 0.30}, 100, 140, 0.35, 0.9),
    # Opel
    CarModelSpec("Opel", "Corsa", 20500, 0.95, 2006, 2025, {"Gasolina": 0.60, "Diésel": 0.30, "Eléctrico": 0.10}, 75, 136, 0.24, 1.8),
    CarModelSpec("Opel", "Astra", 26500, 0.94, 2008, 2025, {"Gasolina": 0.40, "Diésel": 0.50, "Híbrido": 0.10}, 95, 180, 0.32, 1.5),
    CarModelSpec("Opel", "Mokka", 27000, 0.97, 2014, 2025, {"Gasolina": 0.52, "Diésel": 0.33, "Eléctrico": 0.15}, 100, 136, 0.38, 1.3),
    # Skoda
    CarModelSpec("Skoda", "Fabia", 20000, 0.99, 2008, 2025, {"Gasolina": 0.75, "Diésel": 0.25}, 75, 150, 0.25, 1.2),
    CarModelSpec("Skoda", "Octavia", 30000, 1.02, 2008, 2025, {"Diésel": 0.55, "Gasolina": 0.35, "Híbrido": 0.10}, 105, 200, 0.48, 1.5),
    CarModelSpec("Skoda", "Kamiq", 26500, 1.02, 2020, 2025, {"Gasolina": 0.90, "Diésel": 0.10}, 95, 150, 0.42, 1.2),
    CarModelSpec("Skoda", "Karoq", 32500, 1.03, 2018, 2025, {"Gasolina": 0.50, "Diésel": 0.50}, 115, 150, 0.52, 1.2),
    # Nissan
    CarModelSpec("Nissan", "Qashqai", 32500, 1.00, 2009, 2025, {"Gasolina": 0.40, "Diésel": 0.40, "Híbrido": 0.20}, 110, 190, 0.48, 2.0),
    CarModelSpec("Nissan", "Juke", 25500, 0.97, 2011, 2025, {"Gasolina": 0.65, "Diésel": 0.20, "Híbrido": 0.15}, 110, 143, 0.42, 1.4),
    CarModelSpec("Nissan", "Leaf", 33500, 0.88, 2015, 2024, {"Eléctrico": 1.0}, 109, 217, 1.00, 0.7),
    # Mazda
    CarModelSpec("Mazda", "Mazda3", 28000, 1.04, 2012, 2025, {"Gasolina": 0.55, "Híbrido": 0.25, "Diésel": 0.20}, 120, 186, 0.35, 1.2),
    CarModelSpec("Mazda", "CX-30", 31500, 1.05, 2020, 2025, {"Híbrido": 0.70, "Gasolina": 0.30}, 122, 186, 0.45, 1.2),
    CarModelSpec("Mazda", "CX-5", 36500, 1.04, 2013, 2025, {"Gasolina": 0.45, "Diésel": 0.45, "Híbrido": 0.10}, 150, 194, 0.52, 1.3),
    # Audi
    CarModelSpec("Audi", "A1", 27500, 1.08, 2011, 2025, {"Gasolina": 0.75, "Diésel": 0.25}, 95, 150, 0.48, 1.3),
    CarModelSpec("Audi", "A3", 34500, 1.10, 2006, 2025, {"Gasolina": 0.42, "Diésel": 0.48, "Híbrido": 0.10}, 110, 204, 0.58, 1.8),
    CarModelSpec("Audi", "A4", 44500, 1.05, 2006, 2025, {"Diésel": 0.65, "Gasolina": 0.25, "Híbrido": 0.10}, 136, 230, 0.68, 1.4),
    CarModelSpec("Audi", "Q3", 43500, 1.11, 2012, 2025, {"Diésel": 0.48, "Gasolina": 0.37, "Híbrido": 0.15}, 140, 245, 0.72, 1.5),
    CarModelSpec("Audi", "Q5", 55500, 1.08, 2010, 2025, {"Diésel": 0.60, "Híbrido": 0.25, "Gasolina": 0.15}, 163, 286, 0.85, 1.1),
    # BMW
    CarModelSpec("BMW", "Serie 1", 34000, 1.09, 2007, 2025, {"Gasolina": 0.45, "Diésel": 0.55}, 116, 224, 0.58, 1.7),
    CarModelSpec("BMW", "Serie 3", 46000, 1.07, 2006, 2025, {"Diésel": 0.60, "Gasolina": 0.25, "Híbrido": 0.15}, 143, 258, 0.72, 1.6),
    CarModelSpec("BMW", "X1", 43500, 1.10, 2011, 2025, {"Diésel": 0.55, "Gasolina": 0.30, "Híbrido": 0.15}, 136, 231, 0.74, 1.5),
    CarModelSpec("BMW", "X3", 57000, 1.07, 2009, 2025, {"Diésel": 0.60, "Híbrido": 0.25, "Gasolina": 0.15}, 177, 286, 0.88, 1.1),
    # Mercedes-Benz
    CarModelSpec("Mercedes-Benz", "Clase A", 37000, 1.11, 2012, 2025, {"Gasolina": 0.45, "Diésel": 0.42, "Híbrido": 0.13}, 116, 218, 0.72, 1.7),
    CarModelSpec("Mercedes-Benz", "Clase C", 48500, 1.08, 2008, 2025, {"Diésel": 0.58, "Gasolina": 0.22, "Híbrido": 0.20}, 136, 258, 0.82, 1.4),
    CarModelSpec("Mercedes-Benz", "GLA", 44500, 1.10, 2014, 2025, {"Diésel": 0.48, "Gasolina": 0.37, "Híbrido": 0.15}, 136, 218, 0.80, 1.4),
    CarModelSpec("Mercedes-Benz", "GLC", 59500, 1.10, 2016, 2025, {"Diésel": 0.52, "Híbrido": 0.35, "Gasolina": 0.13}, 170, 313, 0.95, 1.1),
    # Volvo
    CarModelSpec("Volvo", "XC40", 41500, 1.06, 2018, 2025, {"Gasolina": 0.35, "Híbrido": 0.45, "Eléctrico": 0.20}, 129, 262, 0.78, 1.2),
    CarModelSpec("Volvo", "XC60", 56500, 1.05, 2011, 2025, {"Diésel": 0.50, "Híbrido": 0.40, "Gasolina": 0.10}, 163, 303, 0.88, 1.1),
    # Cupra
    CarModelSpec("Cupra", "Formentor", 38500, 1.10, 2021, 2025, {"Gasolina": 0.55, "Híbrido": 0.45}, 150, 310, 0.82, 1.5),
    CarModelSpec("Cupra", "León", 36500, 1.07, 2021, 2025, {"Gasolina": 0.50, "Híbrido": 0.50}, 150, 300, 0.85, 1.1),
    # Tesla
    CarModelSpec("Tesla", "Model 3", 43500, 1.03, 2019, 2025, {"Eléctrico": 1.0}, 283, 460, 1.00, 1.4),
    CarModelSpec("Tesla", "Model Y", 47500, 1.05, 2021, 2025, {"Eléctrico": 1.0}, 299, 514, 1.00, 1.2),
    # MG
    CarModelSpec("MG", "ZS", 21000, 0.93, 2021, 2025, {"Gasolina": 0.65, "Eléctrico": 0.25, "Híbrido": 0.10}, 106, 177, 0.45, 1.3),
    CarModelSpec("MG", "MG4", 31500, 0.94, 2022, 2025, {"Eléctrico": 1.0}, 170, 204, 1.00, 1.0),
    # Fiat
    CarModelSpec("Fiat", "500", 18000, 0.98, 2008, 2025, {"Gasolina": 0.45, "Híbrido": 0.40, "Eléctrico": 0.15}, 69, 118, 0.28, 1.6),
    CarModelSpec("Fiat", "Panda", 15500, 0.95, 2008, 2025, {"Gasolina": 0.60, "Híbrido": 0.35, "Diésel": 0.05}, 69, 85, 0.12, 1.1),
    CarModelSpec("Fiat", "Tipo", 21500, 0.90, 2016, 2024, {"Gasolina": 0.45, "Diésel": 0.45, "Híbrido": 0.10}, 95, 130, 0.18, 1.0),
)

_HIGH_DEMAND_PROVINCES: dict[str, float] = {
    "Madrid": 1.035,
    "Barcelona": 1.030,
    "Baleares": 1.040,
    "Vizcaya": 1.025,
    "Guipúzcoa": 1.025,
    "Álava": 1.020,
    "Navarra": 1.015,
    "Málaga": 1.015,
    "Valencia": 1.010,
    "Alicante": 1.005,
    "Las Palmas": 1.015,
    "Santa Cruz de Tenerife": 1.015,
    "Sevilla": 1.000,
    "Zaragoza": 0.995,
}

_PROVINCE_BASE_WEIGHTS: dict[str, float] = {
    "Madrid": 18.0,
    "Barcelona": 14.0,
    "Valencia": 7.5,
    "Sevilla": 5.5,
    "Málaga": 5.0,
    "Alicante": 4.8,
    "Vizcaya": 3.2,
    "Murcia": 3.0,
    "Zaragoza": 2.6,
    "Baleares": 2.5,
    "La Coruña": 2.4,
    "Las Palmas": 2.3,
    "Asturias": 2.1,
    "Pontevedra": 2.0,
    "Granada": 1.9,
    "Santa Cruz de Tenerife": 1.8,
    "Tarragona": 1.7,
    "Cádiz": 1.7,
    "Girona": 1.5,
    "Toledo": 1.4,
    "Córdoba": 1.4,
    "Valladolid": 1.3,
    "Castellón": 1.3,
    "Navarra": 1.3,
    "Guipúzcoa": 1.2,
    "Cantabria": 1.1,
    "Badajoz": 1.1,
    "Almería": 1.1,
}


def _province_probabilities() -> np.ndarray:
    weights = np.array(
        [_PROVINCE_BASE_WEIGHTS.get(prov, 0.45) for prov in SPANISH_PROVINCES],
        dtype=float,
    )
    return weights / weights.sum()


def generate_synthetic_dataset(
    n_samples: int = 20_000,
    reference_year: int = DEFAULT_REFERENCE_YEAR,
    seed: int = 42,
) -> pd.DataFrame:
    """Genera un dataset sintético calibrado al mercado particular español."""
    if n_samples < 100:
        raise ValueError("n_samples debe ser al menos 100 para generar un dataset válido.")

    rng = np.random.default_rng(seed)

    model_weights = np.array([spec.popularity for spec in CAR_CATALOG_SPECS], dtype=float)
    model_weights /= model_weights.sum()
    chosen_indices = rng.choice(len(CAR_CATALOG_SPECS), size=n_samples, p=model_weights)

    prov_probs = _province_probabilities()
    provinces = rng.choice(SPANISH_PROVINCES, size=n_samples, p=prov_probs)

    makes: list[str] = []
    models: list[str] = []
    years = np.empty(n_samples, dtype=int)
    kms = np.empty(n_samples, dtype=int)
    fuels: list[str] = []
    transmissions: list[str] = []
    power_cvs = np.empty(n_samples, dtype=int)
    dgt_labels: list[str] = []
    prices = np.empty(n_samples, dtype=float)

    for idx, spec_idx in enumerate(chosen_indices):
        spec = CAR_CATALOG_SPECS[int(spec_idx)]
        max_y = min(spec.max_year, reference_year)
        min_y = min(spec.min_year, max_y)

        # Sesgo realista hacia coches de 2 a 11 años de antigüedad en portales P2P.
        year_span = max(1, max_y - min_y + 1)
        age_weights = np.array(
            [1.0 + 0.14 * (y - min_y) for y in range(min_y, max_y + 1)],
            dtype=float,
        )
        age_weights /= age_weights.sum()
        year = int(rng.choice(np.arange(min_y, max_y + 1), p=age_weights))
        car_age = max(0, reference_year - year)

        fuel_names = list(spec.fuels.keys())
        fuel_probs = np.array(list(spec.fuels.values()), dtype=float)
        # Antes de 2015 apenas había híbridos/eléctricos fuera de excepciones.
        if year < 2014 and "Híbrido" in fuel_names and spec.make != "Toyota":
            h_idx = fuel_names.index("Híbrido")
            fuel_probs[h_idx] *= 0.15
        if year < 2015 and "Eléctrico" in fuel_names:
            e_idx = fuel_names.index("Eléctrico")
            fuel_probs[e_idx] *= 0.10
        if fuel_probs.sum() <= 0:
            fuel_probs = np.ones_like(fuel_probs)
        fuel_probs /= fuel_probs.sum()
        fuel = str(rng.choice(fuel_names, p=fuel_probs))

        if fuel == "Eléctrico":
            transmission = "Automático"
        elif fuel == "Híbrido" and spec.make in {"Toyota", "Kia", "Hyundai", "Lexus"}:
            transmission = "Automático"
        else:
            auto_p = spec.auto_prob + (0.12 if year >= 2019 else -0.08)
            auto_p = float(np.clip(auto_p, 0.05, 0.98))
            transmission = "Automático" if rng.random() < auto_p else "Manual"

        # Kilometraje anual realista según combustible y edad.
        annual_km_mean = {
            "Diésel": 17_500.0,
            "Gasolina": 11_500.0,
            "Híbrido": 13_000.0,
            "Eléctrico": 11_500.0,
        }[fuel]
        annual_km = rng.normal(loc=annual_km_mean, scale=3_800.0)
        annual_km = float(np.clip(annual_km, 3_500.0, 32_000.0))
        effective_age = max(0.35, float(car_age))
        km_raw = int(round(effective_age * annual_km / 500.0) * 500)
        km = int(np.clip(km_raw, 1_500, 390_000))

        # Potencia dentro del rango realista del modelo.
        power_cv = int(round(rng.uniform(spec.power_min, spec.power_max) / 5.0) * 5)
        power_cv = max(55, power_cv)

        dgt_label = calculate_dgt_label(year=year, fuel=fuel)
        province = str(provinces[idx])

        # Cálculo económico de precio justo entre particulares.
        # 1) Depreciación por antigüedad (curva realista con suelo residual).
        age_factor = 0.11 + 0.89 * np.exp(-0.145 * car_age)
        age_factor *= 0.88 + 0.12 * spec.retention
        if year >= reference_year - 1:
            age_factor = max(age_factor, 0.82)

        # 2) Impacto del kilometraje total y de uso intensivo/bajo respecto a la media.
        km_factor = float(np.exp(-0.0023 * (km / 1_000.0)))
        expected_km = max(8_000.0, car_age * 13_500.0)
        usage_ratio = (km - expected_km) / 100_000.0
        usage_adj = float(np.clip(1.0 - 0.07 * usage_ratio, 0.86, 1.10))

        # 3) Potencia relativa dentro del modelo.
        mid_power = 0.5 * (spec.power_min + spec.power_max)
        power_factor = float(np.clip(1.0 + 0.22 * ((power_cv - mid_power) / max(mid_power, 60.0)), 0.88, 1.24))

        # 4) Transmisión, combustible y etiqueta DGT (ZBE en España).
        trans_factor = 1.07 if transmission == "Automático" else 1.00
        fuel_factor = {
            "Gasolina": 1.00,
            "Diésel": 0.97 if year >= 2019 else 0.99,
            "Híbrido": 1.09,
            "Eléctrico": 0.94 if car_age >= 5 else 1.02,
        }[fuel]
        dgt_factor = {
            "0": 1.05,
            "ECO": 1.06,
            "C": 1.00,
            "B": 0.93,
            "Sin etiqueta": 0.82,
        }[dgt_label]

        # Penalización extra sin etiqueta en grandes ciudades con ZBE estrictas.
        if dgt_label == "Sin etiqueta" and province in {"Madrid", "Barcelona"}:
            dgt_factor *= 0.93

        prov_factor = _HIGH_DEMAND_PROVINCES.get(province, 0.985)
        noise = float(np.exp(rng.normal(0.0, 0.055)))

        raw_price = (
            spec.base_price
            * age_factor
            * km_factor
            * usage_adj
            * power_factor
            * trans_factor
            * fuel_factor
            * dgt_factor
            * prov_factor
            * noise
        )
        rounded_price = float(np.clip(round(raw_price / 50.0) * 50.0, 1_200.0, 120_000.0))

        makes.append(spec.make)
        models.append(spec.model)
        years[idx] = year
        kms[idx] = km
        fuels.append(fuel)
        transmissions.append(transmission)
        power_cvs[idx] = power_cv
        dgt_labels.append(dgt_label)
        prices[idx] = rounded_price

    df = pd.DataFrame(
        {
            "make": makes,
            "model": models,
            "year": years,
            "km": kms,
            "fuel": fuels,
            "transmission": transmissions,
            "power_cv": power_cvs,
            "dgt_label": dgt_labels,
            "province": provinces,
            "price_eur": prices,
        }
    )
    return df[RAW_COLUMNS]
