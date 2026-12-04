"""Tests unitarios del redactor local inteligente de anuncios."""

from unittest.mock import MagicMock

import httpx

from app.config import Settings
from app.schemas import AdGenerationRequest, AestheticChecklist, ValuationRequest
from app.services.ad_generator import generate_classified_ad
from app.services.note_polisher import _GEMINI_RATE_LIMITER


def test_generate_ad_wallapop_highlights_and_notes() -> None:
    req = AdGenerationRequest(
        vehicle=ValuationRequest(
            make="toyota",
            model="Corolla",
            year=2021,
            km=38_000,
            fuel="hibrido",
            transmission="automatico",
            power_cv=140,
            province="Madrid",
            condition="Excelente",
            checklist=AestheticChecklist(
                bodywork_clean=True,
                maintenance_up_to_date=True,
                single_owner=True,
            ),
        ),
        suggested_price_eur=19_900,
        fair_price_eur=19_600,
        platform="wallapop",
        extra_notes="Incluye segundo juego de llaves y alfombrillas de goma.",
    )
    ad = generate_classified_ad(req)

    assert ad.platform == "wallapop"
    assert ad.generator_mode == "local_smart_template"
    assert "Toyota Corolla 2021" in ad.title
    assert "19.900 €" in ad.full_text
    assert "Etiqueta ECO" in ad.full_text
    assert "Único propietario" in ad.highlights
    assert "ITV y mantenimiento al día" in ad.highlights
    assert "segundo juego de llaves" in ad.full_text


def test_generate_ad_coches_net_format() -> None:
    req = AdGenerationRequest(
        vehicle=ValuationRequest(
            make="seat",
            model="León",
            year=2019,
            km=82_000,
            fuel="Gasolina",
            transmission="Manual",
            power_cv=150,
            province="Valencia",
            condition="Bueno",
        ),
        suggested_price_eur=14_500,
        platform="coches_net",
    )
    ad = generate_classified_ad(req)

    assert ad.platform == "coches_net"
    assert "Características principales" in ad.body
    assert "Estado y mantenimiento" in ad.body
    assert "OBSERVACIONES DEL PROPIETARIO" not in ad.body
    assert "FICHA TÉCNICA RESUMIDA" not in ad.body
    assert "14.500 €" in ad.full_text
    assert "SEAT León" in ad.title
    assert any("150 CV" in h for h in ad.highlights)


def test_polish_seller_notes_and_high_km_highlight() -> None:
    req = AdGenerationRequest(
        vehicle=ValuationRequest(
            make="Honda",
            model="Civic",
            year=2002,
            km=217_000,
            fuel="Gasolina",
            transmission="Manual",
            power_cv=110,
            province="Madrid",
            condition="Bueno",
            checklist=AestheticChecklist(maintenance_up_to_date=True),
        ),
        suggested_price_eur=2_150,
        fair_price_eur=2_000,
        platform="coches_net",
        extra_notes=(
            "Motor 1.6vtec, tiene pequeños fallos de chapa y pintura pero "
            "mecanicamente va perfecto. se vende por falta de uso nunca ha dado ningun fallo"
        ),
    )
    ad = generate_classified_ad(req)

    assert "1.6 VTEC" in ad.full_text
    assert "1. 6" not in ad.full_text
    assert "Motor 1." not in ad.full_text
    assert "mecánicamente funciona a la perfección" in ad.full_text
    assert "ningún fallo" in ad.full_text
    assert "por falta de uso" in ad.full_text
    assert "OBSERVACIONES DEL PROPIETARIO" not in ad.full_text
    assert "Nunca ha dado ningún fallo." in ad.full_text
    assert not any("Kilometraje contenido" in h for h in ad.highlights)


def test_local_spellchecker_and_colloquial_polish() -> None:
    req = AdGenerationRequest(
        vehicle=ValuationRequest(
            make="Honda",
            model="Civic",
            year=2002,
            km=218_000,
            fuel="Gasolina",
            transmission="Manual",
            power_cv=105,
            province="Madrid",
            condition="Regular",
        ),
        suggested_price_eur=2_050,
        platform="wallapop",
        extra_notes=(
            "motor 1.6 vtec, tiene sus cosas de chapa y pintura pero mecanicamente "
            "va perfecto, nunca ha dado nigun fallo, se vende por falta de uso"
        ),
    )
    ad = generate_classified_ad(req)

    assert ad.generator_mode == "local_smart_template"
    assert "1.6 VTEC" in ad.full_text
    assert "pequeños detalles propios del uso en chapa y pintura" in ad.full_text
    assert "mecánicamente funciona a la perfección" in ad.full_text
    assert "ningún fallo" in ad.full_text
    assert "nigun" not in ad.full_text
    assert "por falta de uso" in ad.full_text


def test_hybrid_gemini_polish_fallback_and_rate_limit(monkeypatch) -> None:
    _GEMINI_RATE_LIMITER.clear()
    settings = Settings(_env_file=None, gemini_api_key="fake-gemini-key", gemini_rate_limit_per_hour=2)
    req = AdGenerationRequest(
        vehicle=ValuationRequest(
            make="Honda",
            model="Civic",
            year=2002,
            km=218_000,
            fuel="Gasolina",
            transmission="Manual",
            power_cv=105,
            province="Madrid",
            condition="Regular",
        ),
        suggested_price_eur=2_050,
        platform="coches_net",
        extra_notes="motor 1.6 vtec, tiene sus cosas de chapa y pintura pero mecanicamente va perfecto",
    )

    ok_response = MagicMock()
    ok_response.status_code = 200
    ok_response.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": (
                                "Equipa el fiable motor 1.6 VTEC. Presenta ligeros roces propios de los años "
                                "en chapa y pintura, pero mecánicamente funciona a la perfección."
                            )
                        }
                    ]
                }
            }
        ]
    }
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: ok_response)

    ad_hybrid = generate_classified_ad(req, settings=settings, client_ip="203.0.113.10")
    assert ad_hybrid.generator_mode == "hybrid_gemini_notes"
    assert "Equipa el fiable motor 1.6 VTEC." in ad_hybrid.full_text

    # Error 429 -> fallback silencioso a local sin romper el endpoint.
    rate_429_response = MagicMock()
    rate_429_response.status_code = 429
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: rate_429_response)

    ad_fallback = generate_classified_ad(req, settings=settings, client_ip="203.0.113.10")
    assert ad_fallback.generator_mode == "local_smart_template"
    assert "mecánicamente funciona a la perfección" in ad_fallback.full_text

    # 3ª petición desde la misma IP supera el límite de 2/hora -> no llama a httpx y usa modo local.
    called = {"count": 0}

    def _fail_if_called(*args, **kwargs):
        called["count"] += 1
        return ok_response

    monkeypatch.setattr(httpx, "post", _fail_if_called)
    ad_limited = generate_classified_ad(req, settings=settings, client_ip="203.0.113.10")
    assert ad_limited.generator_mode == "local_smart_template"
    assert called["count"] == 0
