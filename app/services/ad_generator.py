"""Redactor local inteligente de anuncios naturales para Wallapop y Coches.net."""

from app.config import Settings
from app.schemas import AdGenerationRequest, AdGenerationResponse
from app.services.dgt import calculate_dgt_label, normalize_fuel
from app.services.note_polisher import polish_seller_notes_smart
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


def generate_classified_ad(
    request: AdGenerationRequest,
    settings: Settings | None = None,
    client_ip: str = "local",
) -> AdGenerationResponse:
    """Genera un anuncio natural, limpio y estructurado listo para publicar."""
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
    if car_age >= 2 and km_per_year < 11_000 and v.km <= 135_000:
        highlights.append(f"Kilometraje contenido ({_format_km(v.km)} en {car_age} años)")
    if dgt_label == "0":
        highlights.append("Etiqueta 0 Emisiones (libre acceso a todas las ZBE)")
    elif dgt_label == "ECO":
        highlights.append("Etiqueta ECO de la DGT (apto para ZBE sin restricciones)")
    elif dgt_label == "C":
        highlights.append("Etiqueta medioambiental C de la DGT")

    if transmission == "Automático":
        highlights.append("Cambio automático")
    if v.power_cv >= 150:
        highlights.append(f"Motor de {v.power_cv} CV")
    if v.condition == "Excelente":
        highlights.append("Estado general impecable")

    checklist = v.checklist
    if checklist.single_owner:
        highlights.append("Único propietario")
    if checklist.maintenance_up_to_date:
        highlights.append("ITV y mantenimiento al día")
    if checklist.bodywork_clean:
        highlights.append("Chapa y pintura en muy buen estado")
    if checklist.interior_well_kept:
        highlights.append("Interior muy cuidado")
    if checklist.tires_good:
        highlights.append("Neumáticos en buen estado")

    if request.fair_price_eur is not None:
        diff_pct = (request.suggested_price_eur - request.fair_price_eur) / max(1, request.fair_price_eur)
        if diff_pct <= 0.02:
            highlights.append("Precio ajustado a mercado")

    if not highlights:
        highlights.append("Listo para circular y probar sin compromiso")

    polished, generator_mode = polish_seller_notes_smart(
        request.extra_notes,
        settings=settings,
        client_ip=client_ip,
        extra_whitelist=(make, model, province),
    )

    price_str = _format_eur(request.suggested_price_eur)
    km_str = _format_km(v.km)
    dgt_text = "Sin distintivo DGT" if dgt_label == "Sin etiqueta" else f"Etiqueta {dgt_label}"
    motor_desc = f"{polished.engine_mention} " if polished.engine_mention else ""
    reason_suffix = f", {polished.sale_reason}" if polished.sale_reason else ""

    checklist_phrases: list[str] = []
    if checklist.single_owner:
        checklist_phrases.append("ha tenido un único propietario")
    if checklist.maintenance_up_to_date:
        checklist_phrases.append("cuenta con ITV y mantenimiento al día")
    if checklist.bodywork_clean and checklist.interior_well_kept:
        checklist_phrases.append("conserva tanto la chapa como el interior muy cuidados")
    elif checklist.bodywork_clean:
        checklist_phrases.append("presenta la chapa y pintura en muy buen estado")
    elif checklist.interior_well_kept:
        checklist_phrases.append("mantiene el interior limpio y muy cuidado")
    if checklist.tires_good:
        checklist_phrases.append("lleva neumáticos con mucha vida útil por delante")

    condition_paragraph_parts = list(polished.detail_sentences)
    if checklist_phrases:
        joined = (
            checklist_phrases[0]
            if len(checklist_phrases) == 1
            else ", ".join(checklist_phrases[:-1]) + " y " + checklist_phrases[-1]
        )
        condition_paragraph_parts.append(joined[0].upper() + joined[1:] + ".")

    if not condition_paragraph_parts:
        condition_paragraph_parts.append(
            f"Vehículo en estado general {v.condition.lower()}, listo para circular."
        )

    state_paragraph = " ".join(condition_paragraph_parts)

    if request.platform == "wallapop":
        title = f"{make} {model} {motor_desc}{v.year} · {v.power_cv} CV · {fuel} — {price_str}".replace("  ", " ")
        intro = (
            f"Vendo mi {make} {model} {motor_desc}de {v.year} en {province}{reason_suffix}. "
            f"Venta directa de particular, sin intermediarios."
        ).replace("  ", " ")

        bullet_highlights = "\n".join(f"• {item}" for item in highlights[:5])
        lines = [
            intro,
            "",
            f"• Año {v.year} · {km_str}",
            f"• Motor {motor_desc}{fuel} de {v.power_cv} CV · Cambio {transmission}".replace("  ", " "),
            f"• {dgt_text} · Estado {v.condition}",
            "",
            state_paragraph,
            "",
            "A destacar:",
            bullet_highlights,
            "",
            f"Precio: {price_str} (algo negociable tras verlo en persona). Se puede ver y probar sin compromiso.",
        ]
        body = "\n".join(lines)
    else:
        title = f"{make} {model} {motor_desc}{v.power_cv} CV {transmission} ({v.year}) - {province}".replace("  ", " ")
        intro = (
            f"Se vende {make} {model} {motor_desc}matriculado en {v.year} con {km_str} en {province}{reason_suffix}. "
            f"Vehículo de particular listo para entregar."
        ).replace("  ", " ")

        lines = [
            intro,
            "",
            "Características principales",
            f"- Combustible y potencia: {fuel} ({motor_desc}{v.power_cv} CV)".replace("  ", " "),
            f"- Cambio: {transmission}",
            f"- Kilometraje: {km_str}",
            f"- Distintivo ambiental: {dgt_text}",
            f"- Estado general: {v.condition}",
            "",
            "Estado y mantenimiento",
            state_paragraph,
            "",
            f"Precio de venta: {price_str}. Trato directo con el propietario; se acepta prueba mecánica en taller de confianza.",
        ]
        body = "\n".join(lines)

    full_text = f"{title}\n\n{body}"
    return AdGenerationResponse(
        platform=request.platform,
        title=title,
        body=body,
        full_text=full_text,
        highlights=highlights,
        suggested_price_eur=request.suggested_price_eur,
        generator_mode=generator_mode,
    )
