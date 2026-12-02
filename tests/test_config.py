"""Tests unitarios de configuración y política BYOK."""

from app.config import Settings


def test_settings_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.allow_server_api_key is False
    assert settings.server_ai_enabled is False
    assert settings.openrouter_default_model == "google/gemini-2.5-flash"
    assert settings.max_photos == 20


def test_server_key_never_exposed_when_disabled() -> None:
    settings = Settings(
        _env_file=None,
        allow_server_api_key=False,
        openrouter_api_key="sk-server-secret",
    )
    assert settings.server_ai_enabled is False
    assert settings.resolve_openrouter_api_key(None) is None
    assert settings.resolve_openrouter_api_key("   ") is None
    assert settings.resolve_openrouter_api_key(" sk-client-key ") == "sk-client-key"


def test_server_key_fallback_only_when_explicitly_allowed() -> None:
    settings = Settings(
        _env_file=None,
        allow_server_api_key=True,
        openrouter_api_key="sk-server-secret",
    )
    assert settings.server_ai_enabled is True
    assert settings.resolve_openrouter_api_key(None) == "sk-server-secret"
    assert settings.resolve_openrouter_api_key("sk-client-key") == "sk-client-key"
