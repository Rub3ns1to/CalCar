"""Esquemas Pydantic de entrada y salida para la API."""

from typing import Literal

from pydantic import BaseModel

from app.services.dgt import DGTLabel, FuelType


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
