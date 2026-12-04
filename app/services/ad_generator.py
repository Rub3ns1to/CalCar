"""Redactor local inteligente de anuncios naturales para Wallapop y Coches.net."""

import re
from dataclasses import dataclass

from app.schemas import AdGenerationRequest, AdGenerationResponse
from app.services.dgt import calculate_dgt_label, normalize_fuel
from ml.schema import (
    DEFAULT_REFERENCE_YEAR,
    normalize_make,
    normalize_model,
    normalize_province,
    normalize_raw_transmission,
)

_ENGINE_CANONICAL: dict[str, str] = {
    "vtec": "VTEC",
    "i-vtec": "i-VTEC",
    "ivtec": "i-VTEC",
    "tdi": "TDI",
    "tsi": "TSI",
    "tfsi": "TFSI",
    "ecotsi": "EcoTSI",
    "puretech": "PureTech",
    "hdi": "HDi",
    "bluehdi": "BlueHDi",
    "dci": "dCi",
    "tce": "TCe",
    "crdi": "CRDi",
    "gdi": "GDi",
    "mpi": "MPi",
    "skyactiv": "Skyactiv",
    "vti": "VTi",
    "thp": "THP",
    "cdti": "CDTi",
    "jtd": "JTD",
    "multijet": "Multijet",
}

_ENGINE_RE = re.compile(
    r"\b(\d)[.,](\d)\s*(i-vtec|ivtec|vtec|bluehdi|ecotsi|puretech|skyactiv|multijet|tfsi|crdi|cdti|tdi|tsi|hdi|dci|tce|gdi|mpi|vti|thp|jtd)\b",
    re.IGNORECASE,
)

_WORD_FIXES: dict[str, str] = {
    "mecanicamente": "mecánicamente",
    "mecanico": "mecánico",
    "mecanica": "mecánica",
    "ningun": "ningún",
    "algun": "algún",
    "tambien": "también",
    "ademas": "además",
    "neumatico": "neumático",
    "neumaticos": "neumáticos",
    "kilometro": "kilómetro",
    "kilometros": "kilómetros",
    "unico": "único",
    "unica": "única",
    "vehiculo": "vehículo",
    "recien": "recién",
    "revision": "revisión",
    "bateria": "batería",
    "distribucion": "distribución",
    "tapiceria": "tapicería",
    "carroceria": "carrocería",
    "automatico": "automático",
    "automatica": "automática",
    "hibrido": "híbrido",
    "hibrida": "híbrida",
    "electrico": "eléctrico",
    "electrica": "eléctrica",
    "diesel": "diésel",
    "estetico": "estético",
    "esteticos": "estéticos",
    "estetica": "estética",
    "esteticas": "estéticas",
    "garantia": "garantía",
    "camara": "cámara",
    "ultimo": "último",
    "ultima": "última",
    "jamas": "jamás",
    "asi": "así",
    "aqui": "aquí",
    "dueno": "dueño",
    "rapido": "rápido",
    "comodo": "cómodo",
    "economico": "económico",
    "pequeno": "pequeño",
    "pequena": "pequeña",
    "pequenos": "pequeños",
    "pequenas": "pequeñas",
    "itv": "ITV",
    "bluetooth": "Bluetooth",
    "carplay": "CarPlay",
    "led": "LED",
}

_WORD_FIX_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in _WORD_FIXES) + r")\b",
    re.IGNORECASE,
)

_CLAUSE_SPLIT_HINT_RE = re.compile(
    r"(?<![.;!\n])\s+(?=(?:se vende por|lo vendo por|nunca ha dado|siempre en garaje|se entrega con|no ha tenido)\b)",
    re.IGNORECASE,
)

_LEADING_ENGINE_CLAUSE_RE = re.compile(
    r"^(?:con\s+)?(?:motor|versión|acabado)?\s*(\d\.\d\s+[A-Za-z0-9-]+)\s*(?:[,:-]\s*(.+))?$",
    re.IGNORECASE,
)

_SALE_REASON_RE = re.compile(
    r"^(?:se vende|lo vendo)\s+(por\s+.+)$",
    re.IGNORECASE,
)


@dataclass
class PolishedNotes:
    """Resultado estructurado tras limpiar y corregir las notas del vendedor."""

    engine_mention: str | None
    sale_reason: str | None
    detail_sentences: list[str]


def _format_eur(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + " €"


def _format_km(km: int) -> str:
    return f"{km:,}".replace(",", ".") + " km"


def _apply_case_preserving_fix(match: re.Match[str]) -> str:
    word = match.group(0)
    replacement = _WORD_FIXES[word.lower()]
    if replacement.isupper() or replacement in {"Bluetooth", "CarPlay"}:
        return replacement
    if word[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def _capitalize_sentence(text: str) -> str:
    text = text.strip(" ,;.")
    if not text:
        return ""
    # Poner coma antes de "pero" cuando une dos ideas en una misma frase.
    text = re.sub(r"(?<!,)\s+pero\b", ", pero", text, flags=re.IGNORECASE)
    text = text[0].upper() + text[1:]
    if not text.endswith((".", "!", "?")):
        text += "."
    return text


def polish_seller_notes(raw_notes: str | None) -> PolishedNotes:
    """Corrige ortografía habitual, separa frases pegadas y ordena notas del vendedor."""
    if not raw_notes or not raw_notes.strip():
        return PolishedNotes(engine_mention=None, sale_reason=None, detail_sentences=[])

    text = " ".join(raw_notes.strip().split())

    # 1. Normalizar denominaciones de motor (ej. "1.6vtec" -> "1.6 VTEC").
    engine_mention: str | None = None

    def _replace_engine(m: re.Match[str]) -> str:
        nonlocal engine_mention
        disp = f"{m.group(1)}.{m.group(2)}"
        badge = _ENGINE_CANONICAL.get(m.group(3).lower(), m.group(3).upper())
        formatted = f"{disp} {badge}"
        if engine_mention is None:
            engine_mention = formatted
        return formatted

    text = _ENGINE_RE.sub(_replace_engine, text)

    # 2. Suavizar expresiones coloquiales y normalizar abreviaturas/tildes.
    text = re.sub(r"\bfallos de chapa\b", "detalles de chapa", text, flags=re.IGNORECASE)
    text = re.sub(r"\ba/c\b", "aire acondicionado", text, flags=re.IGNORECASE)
    text = _WORD_FIX_RE.sub(_apply_case_preserving_fix, text)

    # 3. Separar frases pegadas sin punto antes de expresiones típicas (respetando decimales como 1.6).
    text = _CLAUSE_SPLIT_HINT_RE.sub(". ", text)

    raw_clauses = [
        part.strip()
        for part in re.split(r"(?:(?<!\d)\.|\.(?!\d)|[;\n])+", text)
        if part.strip()
    ]

    sale_reason: str | None = None
    detail_sentences: list[str] = []

    for clause in raw_clauses:
        # Comprobar si empieza por mención al motor ("Motor 1.6 VTEC, tiene pequeños detalles...").
        engine_match = _LEADING_ENGINE_CLAUSE_RE.match(clause)
        if engine_match and (
            engine_match.group(1) == engine_mention
            or clause.lower().startswith(("motor ", "versión ", "acabado "))
        ):
            if engine_mention is None:
                engine_mention = engine_match.group(1)
            remainder = (engine_match.group(2) or "").strip()
            if not remainder:
                continue
            clause = remainder

        # Extraer motivo de venta ("se vende por falta de uso").
        reason_match = _SALE_REASON_RE.match(clause)
        if reason_match:
            sale_reason = reason_match.group(1).strip().rstrip(".")
            if sale_reason:
                sale_reason = sale_reason[0].lower() + sale_reason[1:]
            continue

        cleaned = _capitalize_sentence(clause)
        if cleaned:
            detail_sentences.append(cleaned)

    return PolishedNotes(
        engine_mention=engine_mention,
        sale_reason=sale_reason,
        detail_sentences=detail_sentences,
    )


def generate_classified_ad(request: AdGenerationRequest) -> AdGenerationResponse:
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

    polished = polish_seller_notes(request.extra_notes)

    price_str = _format_eur(request.suggested_price_eur)
    km_str = _format_km(v.km)
    dgt_text = "Sin distintivo DGT" if dgt_label == "Sin etiqueta" else f"Etiqueta {dgt_label}"
    motor_desc = f"{polished.engine_mention} " if polished.engine_mention else ""
    reason_suffix = f", {polished.sale_reason}" if polished.sale_reason else ""

    # Construir párrafo natural de estado y mantenimiento evitando duplicar datos.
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
        generator_mode="local_smart_template",
    )
