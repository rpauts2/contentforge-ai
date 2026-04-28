"""Tests for AI-content detection pre-check.

The fail-open philosophy (if detector is broken → let it through) is
critical: we don't want a detector API outage to halt every publish.
These tests verify that stance explicitly.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from app.core.config import settings
from app.modules import ai_detection


def test_needs_check_respects_csv_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ai_detection_platforms", "advego_store,iwriter")
    assert ai_detection.needs_check("advego_store") is True
    assert ai_detection.needs_check("IWriter") is True  # case-insensitive
    assert ai_detection.needs_check("vk") is False


def test_disabled_provider_fails_open(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ai_detection_provider", "")
    result = ai_detection.check_text("whatever")
    assert result.human_enough is True
    assert result.provider == "disabled"


def test_originality_high_ai_score_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ai_detection_provider", "originality")
    monkeypatch.setattr(settings, "originality_api_key", "oai-test")
    monkeypatch.setattr(settings, "ai_detection_max_score", 0.3)

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        return httpx.Response(
            200,
            json={"score": {"ai": 0.85, "original": 0.15}},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    result = ai_detection.check_text("suspiciously clean prose")
    assert result.ai_score == pytest.approx(0.85)
    assert result.human_enough is False


def test_originality_below_threshold_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ai_detection_provider", "originality")
    monkeypatch.setattr(settings, "originality_api_key", "oai-test")
    monkeypatch.setattr(settings, "ai_detection_max_score", 0.3)

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        return httpx.Response(
            200,
            json={"score": {"ai": 0.1, "original": 0.9}},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    result = ai_detection.check_text("messy organic prose")
    assert result.human_enough is True


def test_originality_http_error_fails_open(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ai_detection_provider", "originality")
    monkeypatch.setattr(settings, "originality_api_key", "oai-test")

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        return httpx.Response(
            500, text="boom", request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    result = ai_detection.check_text("any text")
    assert result.human_enough is True
    assert "fail-open" in result.reason


def test_gptzero_high_score_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ai_detection_provider", "gptzero")
    monkeypatch.setattr(settings, "gptzero_api_key", "gz-test")
    monkeypatch.setattr(settings, "ai_detection_max_score", 0.4)

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        return httpx.Response(
            200,
            json={"documents": [{"completely_generated_prob": 0.92}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    result = ai_detection.check_text("some text")
    assert result.human_enough is False
    assert result.ai_score == pytest.approx(0.92)


def test_gptzero_malformed_response_fails_open(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ai_detection_provider", "gptzero")
    monkeypatch.setattr(settings, "gptzero_api_key", "gz-test")

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": "shape"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    result = ai_detection.check_text("text")
    assert result.human_enough is True


def test_missing_api_key_fails_open(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ai_detection_provider", "originality")
    monkeypatch.setattr(settings, "originality_api_key", "")
    result = ai_detection.check_text("text")
    assert result.human_enough is True
    assert "missing" in result.reason.lower()
