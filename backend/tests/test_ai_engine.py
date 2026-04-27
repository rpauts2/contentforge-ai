import pytest

from app.services.ai_engine import get_ai_engine
from app.services.ai_engine.engine import NoProviderAvailableError


def test_engine_has_no_providers_when_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "openai_api_key", "")
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "custom_openai_base_url", "")
    monkeypatch.setattr(settings, "custom_openai_api_key", "")

    get_ai_engine.cache_clear()
    engine = get_ai_engine()
    assert engine.configured_providers() == []
    with pytest.raises(NoProviderAvailableError):
        engine.complete(system="s", user="u")
    get_ai_engine.cache_clear()
