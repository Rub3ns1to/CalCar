"""Tests de configuración de infraestructura Docker, Nginx, CI y entrypoint."""

from pathlib import Path

from scripts import docker_entrypoint

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_dockerfile_contains_hardening_and_entrypoint() -> None:
    content = (ROOT_DIR / "Dockerfile").read_text(encoding="utf-8")
    for expected in (
        "libgomp1",
        "USER appuser",
        "HEALTHCHECK",
        "EXPOSE 8002",
        "scripts/docker_entrypoint.py",
    ):
        assert expected in content


def test_docker_compose_and_nginx_configuration() -> None:
    compose = (ROOT_DIR / "docker-compose.yml").read_text(encoding="utf-8")
    for expected in ("8002:80", "nginx:", "trainer:", "profiles:", "service_healthy"):
        assert expected in compose

    nginx_conf = (ROOT_DIR / "nginx" / "default.conf").read_text(encoding="utf-8")
    for expected in (
        "server_tokens off;",
        "X-Content-Type-Options",
        "X-Frame-Options",
        "X-Forwarded-For",
        "proxy_pass http://api:8002;",
    ):
        assert expected in nginx_conf


def test_github_ci_workflow_exists() -> None:
    ci_path = ROOT_DIR / ".github" / "workflows" / "ci.yml"
    assert ci_path.exists()
    content = ci_path.read_text(encoding="utf-8")
    assert "pytest -v" in content
    assert "docker build" in content


def test_docker_entrypoint_ensure_model_exists(tmp_path: Path, monkeypatch) -> None:
    model_path = tmp_path / "car_price_pipeline.joblib"
    metrics_path = tmp_path / "metrics.json"
    calls: list[tuple[Path, Path]] = []

    def _fake_train(output_model: Path, output_metrics: Path) -> dict:
        calls.append((output_model, output_metrics))
        output_model.write_bytes(b"trained")
        return {}

    monkeypatch.setattr(docker_entrypoint, "train_and_save", _fake_train)

    # Si no existe el modelo, entrena y devuelve True.
    assert docker_entrypoint.ensure_model_exists(model_path, metrics_path) is True
    assert len(calls) == 1

    # Si ya existe, lo reutiliza y no vuelve a entrenar.
    assert docker_entrypoint.ensure_model_exists(model_path, metrics_path) is False
    assert len(calls) == 1


def test_requirements_pins_compatible_opentelemetry() -> None:
    reqs = (ROOT_DIR / "requirements.txt").read_text(encoding="utf-8")
    assert "opentelemetry-api>=1.44,<1.46" in reqs
