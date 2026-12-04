"""Pulidor híbrido de notas del vendedor (corrector español local + Google AI Studio opcional)."""

from collections import defaultdict, deque
from dataclasses import dataclass
from functools import lru_cache
import re
import threading
import time
from typing import Iterable, Literal

import httpx
from spellchecker import SpellChecker

from app.config import Settings
from ml.schema import strip_accents

GeneratorMode = Literal["local_smart_template", "hybrid_gemini_notes"]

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
    "nigun": "ningún",
    "nimgun": "ningún",
    "algun": "algún",
    "tambien": "también",
    "tamien": "también",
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
    "revisiones": "revisiones",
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

# Términos técnicos y formas verbales frecuentes que el diccionario lematizado de pyspellchecker no incluye.
_PROTECTED_TERMS: frozenset[str] = frozenset(
    {
        *(_ENGINE_CANONICAL.keys()),
        "vtec",
        "ivtec",
        "itv",
        "cv",
        "km",
        "kms",
        "zbe",
        "eco",
        "dgt",
        "dsg",
        "cvt",
        "pdk",
        "stronic",
        "tiptronic",
        "isofix",
        "abs",
        "esp",
        "gps",
        "usb",
        "led",
        "bixenon",
        "xenon",
        "carplay",
        "android",
        "bluetooth",
        "start",
        "stop",
        "climatizador",
        "alfombrillas",
        "parachoques",
        "paragolpes",
        "retrovisores",
        "elevalunas",
        "llantas",
        "embrague",
        "bujias",
        "pastillas",
        "amortiguadores",
        "garaje",
        "tiene",
        "tienen",
        "tenia",
        "tenía",
        "tuvo",
        "incluye",
        "incluyen",
        "incluido",
        "incluida",
        "equipa",
        "equipado",
        "equipada",
        "vende",
        "vendo",
        "funciona",
        "funcionan",
        "presenta",
        "conserva",
        "mantiene",
        "lleva",
        "llevan",
        "cuenta",
        "necesita",
        "puede",
        "pueden",
        "hice",
        "hizo",
        "hecho",
        "hecha",
        "dado",
        "cambiado",
        "cambiada",
        "cambiados",
        "cambiadas",
        "pasada",
        "pasado",
        "pintado",
        "pintada",
        "cuidado",
        "cuidada",
        "cuidados",
        "cuidadas",
        "revisado",
        "revisada",
        "impecable",
        "perfecto",
        "perfecta",
        "perfectos",
        "perfectas",
        "esta",
        "está",
        "estan",
        "están",
        "hay",
        "han",
        "son",
        "del",
        "los",
        "las",
        "una",
        "unos",
        "unas",
        "sus",
        "con",
        "sin",
        "por",
        "para",
        "pero",
        "como",
        "todo",
        "toda",
        "todos",
        "todas",
        "siempre",
        "nunca",
        "años",
        "año",
        "meses",
        "dias",
        "días",
        "llaves",
        "ruedas",
        "frenos",
        "discos",
        "aceite",
        "filtros",
        "correa",
        "cadena",
        "pintura",
        "chapa",
        "interior",
        "exterior",
        "roces",
        "arañazos",
        "golpes",
    }
)

_STYLE_REPLACEMENTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"\btiene sus cosas de chapa y pintura\b", re.IGNORECASE),
        "presenta pequeños detalles propios del uso en chapa y pintura",
    ),
    (
        re.compile(r"\bcosas de chapa y pintura\b", re.IGNORECASE),
        "pequeños detalles en chapa y pintura",
    ),
    (
        re.compile(r"\bcosas de chapa\b", re.IGNORECASE),
        "ligeros detalles de chapa",
    ),
    (
        re.compile(r"\bfallos de chapa\b", re.IGNORECASE),
        "detalles de chapa",
    ),
    (
        re.compile(r"\bva perfecto\b", re.IGNORECASE),
        "funciona a la perfección",
    ),
    (
        re.compile(r"\bva como la seda\b", re.IGNORECASE),
        "funciona con total suavidad",
    ),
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

_ALPHA_WORD_RE = re.compile(r"\b[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{3,}\b")


@dataclass
class PolishedNotes:
    """Resultado estructurado tras limpiar y corregir las notas del vendedor."""

    engine_mention: str | None
    sale_reason: str | None
    detail_sentences: list[str]


class IPRateLimiter:
    """Limitador sencillo en memoria por IP (ventana deslizante de 1 hora)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_seconds: int = 3600) -> bool:
        if limit <= 0:
            return False
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


_GEMINI_RATE_LIMITER = IPRateLimiter()


@lru_cache(maxsize=1)
def _get_spanish_spellchecker() -> SpellChecker:
    spell = SpellChecker(language="es")
    spell.word_frequency.load_words(list(_WORD_FIXES.values()) + list(_PROTECTED_TERMS))
    return spell


def _is_inflection_in_dict(word_low: str, spell: SpellChecker) -> bool:
    """Comprueba si una palabra es plural o flexión femenina de un lema del diccionario."""
    if word_low in spell:
        return True
    if word_low.endswith("s") and word_low[:-1] in spell:
        return True
    if word_low.endswith("es") and word_low[:-2] in spell:
        return True
    if word_low.endswith("a") and (word_low[:-1] + "o") in spell:
        return True
    if word_low.endswith("as") and (word_low[:-2] + "o") in spell:
        return True
    return False


def _apply_case_preserving_fix(match: re.Match[str]) -> str:
    word = match.group(0)
    replacement = _WORD_FIXES[word.lower()]
    if replacement.isupper() or replacement in {"Bluetooth", "CarPlay"}:
        return replacement
    if word[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def _spellcheck_unknown_words(text: str, extra_whitelist: Iterable[str]) -> str:
    spell = _get_spanish_spellchecker()
    protected = set(_PROTECTED_TERMS)
    for item in extra_whitelist:
        for token in _ALPHA_WORD_RE.findall(str(item)):
            protected.add(token.lower())

    def _replace_word(match: re.Match[str]) -> str:
        word = match.group(0)
        if word.isupper():
            return word
        low = word.lower()
        if low in protected or _is_inflection_in_dict(low, spell):
            return word

        candidates = spell.candidates(low) or set()
        if not candidates:
            return word

        # 1. Priorizar corrección solo por tildes/diacríticos (seguro al 100 %).
        stripped_low = strip_accents(low)
        accent_matches = [c for c in candidates if strip_accents(c) == stripped_low]
        if accent_matches:
            best = max(accent_matches, key=lambda c: spell.word_usage_frequency(c))
        else:
            # 2. Errata real: solo corregir si el candidato tiene frecuencia sólida para evitar falsos positivos.
            best = spell.correction(low) or ""
            if not best or best == low or spell.word_usage_frequency(best) < 2e-06:
                return word

        if word[0].isupper():
            return best[0].upper() + best[1:]
        return best

    return _ALPHA_WORD_RE.sub(_replace_word, text)


def _capitalize_sentence(text: str) -> str:
    text = text.strip(" ,;.")
    if not text:
        return ""
    text = re.sub(r"(?<!,)\s+pero\b", ", pero", text, flags=re.IGNORECASE)
    text = text[0].upper() + text[1:]
    if not text.endswith((".", "!", "?")):
        text += "."
    return text


def _segment_into_polished_notes(
    text: str,
    engine_mention: str | None = None,
) -> PolishedNotes:
    text = _CLAUSE_SPLIT_HINT_RE.sub(". ", text)
    raw_clauses = [
        part.strip()
        for part in re.split(r"(?:(?<!\d)\.|\.(?!\d)|[;\n])+", text)
        if part.strip()
    ]

    sale_reason: str | None = None
    detail_sentences: list[str] = []

    for clause in raw_clauses:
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


def _normalize_engine_mentions(text: str) -> tuple[str, str | None]:
    engine_mention: str | None = None

    def _replace_engine(m: re.Match[str]) -> str:
        nonlocal engine_mention
        disp = f"{m.group(1)}.{m.group(2)}"
        badge = _ENGINE_CANONICAL.get(m.group(3).lower(), m.group(3).upper())
        formatted = f"{disp} {badge}"
        if engine_mention is None:
            engine_mention = formatted
        return formatted

    return _ENGINE_RE.sub(_replace_engine, text), engine_mention


def polish_notes_locally(
    raw_notes: str | None,
    extra_whitelist: Iterable[str] = (),
) -> PolishedNotes:
    """Corrige ortografía, tildes y expresiones habituales 100 % en local."""
    if not raw_notes or not raw_notes.strip():
        return PolishedNotes(engine_mention=None, sale_reason=None, detail_sentences=[])

    text = " ".join(raw_notes.strip().split())

    # 1. Normalizar siglas de motor ("1.6vtec" -> "1.6 VTEC").
    text, engine_mention = _normalize_engine_mentions(text)

    # 2. Suavizar expresiones coloquiales y normalizar palabras frecuentes antes del corrector.
    text = re.sub(r"\ba/c\b", "aire acondicionado", text, flags=re.IGNORECASE)
    for pattern, replacement in _STYLE_REPLACEMENTS:
        text = pattern.sub(replacement, text)
    text = _WORD_FIX_RE.sub(_apply_case_preserving_fix, text)

    # 3. Corrector ortográfico español seguro sobre posibles erratas restantes.
    text = _spellcheck_unknown_words(text, extra_whitelist=extra_whitelist)

    # 4. Segmentar respetando decimales y extraer motivo de venta.
    return _segment_into_polished_notes(text, engine_mention=engine_mention)


def _call_gemini_polisher(
    raw_notes: str,
    api_key: str,
    model: str,
    timeout_seconds: float,
) -> str | None:
    """Reescribe de forma natural y sin faltas únicamente las notas del vendedor."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    prompt = (
        "Eres un editor de anuncios de coches de segunda mano en España. "
        "Corrige la ortografía, tildes y gramática del siguiente texto de notas de un particular "
        "y redáctalo de forma más natural, cuidada y atractiva en español (1 o 2 frases breves). "
        "Mantén exactamente los hechos reales (motor, detalles estéticos, mantenimiento, motivo de venta) "
        "sin inventar equipamiento ni datos nuevos. Responde SOLO con el texto final limpio, sin comillas ni encabezados.\n\n"
        f"Notas del vendedor: {raw_notes}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 180},
    }
    try:
        response = httpx.post(
            url,
            params={"key": api_key},
            json=payload,
            timeout=timeout_seconds,
        )
        if response.status_code != 200:
            return None
        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            return None
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(str(part.get("text", "")) for part in parts).strip()
        return text or None
    except Exception:  # noqa: BLE001
        return None


def polish_seller_notes_smart(
    raw_notes: str | None,
    settings: Settings | None = None,
    client_ip: str = "local",
    extra_whitelist: Iterable[str] = (),
) -> tuple[PolishedNotes, GeneratorMode]:
    """Pule las notas con Google AI Studio si está activo y permitido, con fallback local."""
    if not raw_notes or not raw_notes.strip():
        return PolishedNotes(engine_mention=None, sale_reason=None, detail_sentences=[]), "local_smart_template"

    local_polished = polish_notes_locally(raw_notes, extra_whitelist=extra_whitelist)

    if settings is not None and settings.gemini_notes_enabled:
        if _GEMINI_RATE_LIMITER.allow(client_ip, limit=settings.gemini_rate_limit_per_hour):
            gemini_text = _call_gemini_polisher(
                raw_notes=raw_notes.strip(),
                api_key=settings.gemini_api_key.strip(),
                model=settings.gemini_model,
                timeout_seconds=settings.gemini_timeout_seconds,
            )
            if gemini_text:
                normalized_text, gem_engine = _normalize_engine_mentions(" ".join(gemini_text.split()))
                gem_parsed = _segment_into_polished_notes(normalized_text, engine_mention=gem_engine)
                merged = PolishedNotes(
                    engine_mention=gem_parsed.engine_mention or local_polished.engine_mention,
                    sale_reason=gem_parsed.sale_reason or local_polished.sale_reason,
                    detail_sentences=gem_parsed.detail_sentences or [_capitalize_sentence(normalized_text)],
                )
                return merged, "hybrid_gemini_notes"

    return local_polished, "local_smart_template"
