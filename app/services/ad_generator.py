"""Redactor local inteligente de anuncios para Wallapop y Coches.net."""

from app.schemas import AdGenerationRequest, AdGenerationResponse
from app.services.dgt import calculate_dgt_label, normalize_fuel
from ml.schema import (
    DEFAULT_REFERENCE_YEAR,
    normalize_make,
    normalize_model,
    normalize_province,
    normalize_raw_transmission,
)


def _format_eur(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + " €"


def _format_km(km: int) -> str:
    return f"{km:,}".replace(",", ".") + " km"


def generate_classified_ad(request: AdGenerationRequest) -> AdGenerationResponse:
    """Genera un anuncio atractivo y estructurado listo para copiar y pegar."""
    v = request.vehicle
    make = normalize_make(v.make)
    model = normalize_model(v.model)
    if not make or not model:
        raise ValueError("La marca y el modelo son obligatorios.")

    fuel = normalize_fuel(v.fuel)
    transmission = normalize_raw_transmission(v.transmission)
    if transmission is None:
        raise ValueError("Transmisión no válida. Usa 'Manual' o 'Automático'.")

    province = normalize_province(v.province)
    dgt_label = v.dgt_label or calculate_dgt_label(year=v.year, fuel=fuel)
    car_age = max(1, DEFAULT_REFERENCE_YEAR - v.year)
    km_per_year = v.km / car_age

    highlights: list[str] = []
    if car_age >= 2 and km_per_year < 11_000:
        highlights.append(f"Kilometraje contenido ({_format_km(v.km)} en {car_age} años)")
    if dgt_label == "0":
        highlights.append("Etiqueta 0 Emisiones (libre acceso a todas las ZBE y ventajas de aparcamiento)")
    elif dgt_label == "ECO":
        highlights.append("Etiqueta ECO de la DGT (apto para ZBE sin restricciones)")
    elif dgt_label == "C":
        highlights.append("Etiqueta medioambiental C de la DGT")

    if transmission == "Automático":
        highlights.append("Cambio automático cómodo para ciudad y carretera")
    if v.power_cv >= 150:
        highlights.append(f"Motor solvente de {v.power_cv} CV")
    if v.condition == "Excelente":
        highlights.append("Estado general excelente y muy cuidado")

    checklist = v.checklist
    if checklist.single_owner:
        highlights.append("Único propietario")
    if checklist.maintenance_up_to_date:
        highlights.append("ITV y mantenimiento al día")
    if checklist.bodywork_clean:
        highlights.append("Chapa y pintura en muy buen estado")
    if checklist.interior_well_kept:
        highlights.append("Interior muy cuidado y limpio")
    if checklist.tires_good:
        highlights.append("Neumáticos con mucha vida útil")

    if request.fair_price_eur is not None:
        diff_pct = (request.suggested_price_eur - request.fair_price_eur) / max(1, request.fair_price_eur)
        if diff_pct <= 0.02:
            highlights.append("Precio ajustado al valor real de mercado entre particulares")

    if not highlights:
        highlights.append("Vehículo equilibrado, listo para circular y probar sin compromiso")

    price_str = _format_eur(request.suggested_price_eur)
    km_str = _format_km(v.km)
    dgt_text = "Sin distintivo DGT" if dgt_label == "Sin etiqueta" else f"Etiqueta {dgt_label}"
    extra = request.extra_notes.strip() if request.extra_notes and request.extra_notes.strip() else None

    if request.platform == "wallapop":
        title = f"{make} {model} {v.year} · {v.power_cv} CV · {fuel} ({dgt_text}) — {price_str}"
        bullet_highlights = "\n".join(f"✅ {item}" for item in highlights[:6])
        lines = [
            f"Vendo mi {make} {model} de {v.year} en {province} por cambio de vehículo. Venta directa entre particulares, sin comisiones de compraventa.",
            "",
            "📋 Datos principales:",
            f"• Año: {v.year}",
            f"• Kilómetros: {km_str}",
            f"• Motor y potencia: {fuel} · {v.power_cv} CV",
            f"• Cambio: {transmission}",
            f"• Distintivo ambiental: {dgt_text}",
            f"• Estado general: {v.condition}",
            "",
            "⭐ Puntos a destacar:",
            bullet_highlights,
        ]
        if extra:
            lines.extend(["", f"📝 Notas adicionales:\n{extra}"])
        lines.extend(
            [
                "",
                f"💶 Precio: {price_str} (algo negociable tras verlo en persona; abstenerse ofertas absurdas o compraventas).",
                "Se puede ver y probar sin compromiso. Cambio de nombre a cargo del comprador.",
            ]
        )
        body = "\n".join(lines)
    else:
        title = f"{make} {model} {fuel} {v.power_cv} CV {transmission} ({v.year}) - {province}"
        bullet_highlights = "\n".join(f"- {item}" for item in highlights)
        lines = [
            f"Se vende {make} {model} matriculado en {v.year} con {km_str}, ubicado en {province}. Vehículo de particular listo para entrega inmediata.",
            "",
            "1. FICHA TÉCNICA RESUMIDA",
            f"- Marca y modelo: {make} {model}",
            f"- Año de matriculación: {v.year}",
            f"- Kilometraje actual: {km_str}",
            f"- Combustible y potencia: {fuel} ({v.power_cv} CV)",
            f"- Transmisión: {transmission}",
            f"- Distintivo ambiental: {dgt_text}",
            f"- Estado declarado: {v.condition}",
            "",
            "2. PUNTOS FUERTES Y MANTENIMIENTO",
            bullet_highlights,
        ]
        if extra:
            lines.extend(["", "3. OBSERVACIONES DEL PROPIETARIO", extra, "", "4. CONDICIONES DE VENTA"])
        else:
            lines.extend(["", "3. CONDICIONES DE VENTA"])
        lines.extend(
            [
                f"- Precio de venta: {price_str} (valoración de mercado entre particulares).",
                "- Trato directo con el propietario, se acepta prueba mecánica en taller de confianza.",
                "- Contacto por chat para concertar visita.",
            ]
        )
        body = "\n".join(lines)

    full_text = f"{title}\n\n{body}"
    return AdGenerationResponse(
        platform=request.platform,
        title=title,
        body=body,
        full_text=full_text,
        highlights=highlights,
        suggested_price_eur=request.suggested_price_eur,
        generator_mode="local_smart_template",
    )
