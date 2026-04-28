import pytest

from app.services.ai_engine import get_ai_engine
from app.services.ai_engine.engine import NoProviderAvailableError


def test_engine_has_no_providers_when_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "openai_api_key", "")
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "cerebras_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "custom_openai_base_url", "")
    monkeypatch.setattr(settings, "custom_openai_api_key", "")

    get_ai_engine.cache_clear()
    engine = get_ai_engine()
    assert engine.configured_providers() == []
    with pytest.raises(NoProviderAvailableError):
        engine.complete(system="s", user="u")
    get_ai_engine.cache_clear()


def test_cerebras_provider_wired_into_free_tier(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "openai_api_key", "")
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "cerebras_api_key", "csk-xxx")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "custom_openai_base_url", "")
    monkeypatch.setattr(settings, "custom_openai_api_key", "")

    get_ai_engine.cache_clear()
    engine = get_ai_engine()
    names = [p.name for p in engine.configured_providers("free")]
    assert "cerebras" in names
    get_ai_engine.cache_clear()


def test_cerebras_complete_hits_openai_compatible_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import httpx

    from app.core.config import settings
    from app.services.ai_engine.cerebras_provider import CerebrasProvider

    monkeypatch.setattr(settings, "cerebras_api_key", "csk-test")

    captured: dict[str, object] = {}

    def fake_post(self: httpx.Client, url: str, **kwargs: object) -> httpx.Response:
        captured["url"] = url
        captured["json"] = kwargs.get("json")
        captured["headers"] = kwargs.get("headers")
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "pong"}}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 1},
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.Client, "post", fake_post)

    result = CerebrasProvider().complete(system="s", user="u")
    assert result.text == "pong"
    assert result.provider == "cerebras"
    assert result.tokens_in == 3 and result.tokens_out == 1
    assert captured["url"] == "https://api.cerebras.ai/v1/chat/completions"
    headers = captured["headers"]
    assert isinstance(headers, dict)
    assert headers["Authorization"] == "Bearer csk-test"
