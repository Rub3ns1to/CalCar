"""Tests de integración para verificar la entrega del frontend y assets estáticos."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_frontend_html_served_at_root() -> None:
    client = TestClient(create_app())
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text
    for expected_id in (
        "CalCar",
        "valuation-form",
        "factors-chart",
        "depreciation-chart",
        "generate-ad-btn",
        "copy-ad-btn",
        "load-sample-btn",
        "photo-input",
        "photo-grid",
        "photo-lightbox",
    ):
        assert expected_id in html


def test_static_assets_are_served() -> None:
    client = TestClient(create_app())
    assets = (
        "/static/favicon.svg",
        "/static/css/styles.css",
        "/static/js/app.js",
        "/static/js/api.js",
        "/static/js/dgt.js",
        "/static/js/form.js",
        "/static/js/charts.js",
        "/static/js/photos.js",
    )
    for asset_path in assets:
        res = client.get(asset_path)
        assert res.status_code == 200, f"Fallo al servir {asset_path}"
        assert len(res.content) > 0
