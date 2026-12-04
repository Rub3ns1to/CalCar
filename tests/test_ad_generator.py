"""Tests unitarios del redactor local inteligente de anuncios."""

from app.schemas import AdGenerationRequest, AestheticChecklist, ValuationRequest
from app.services.ad_generator import generate_classified_ad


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
    assert "FICHA TÉCNICA RESUMIDA" in ad.body
    assert "14.500 €" in ad.full_text
    assert "SEAT León" in ad.title
    assert any("150 CV" in h for h in ad.highlights)
