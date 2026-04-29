"""Tests for browser-automation publishers.

These tests verify the *plumbing* (factory wiring, no-session + no-
playwright fallbacks, error translation). We don't spin up a real
browser in CI — that's a manual operator step via
``python -m app.scripts.browser_login``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import settings
from app.modules.browser_publishers import (
    AdvegoStorePublisher,
    BoostyPublisher,
    KworkPublisher,
    available_browser_publishers,
    get_browser_publisher,
)
from app.modules.publisher import get_publisher


def test_get_browser_publisher_returns_correct_class() -> None:
    assert isinstance(get_browser_publisher("boosty"), BoostyPublisher)
    assert isinstance(get_browser_publisher("kwork"), KworkPublisher)
    assert isinstance(get_browser_publisher("advego_store"), AdvegoStorePublisher)
    assert get_browser_publisher("unknown") is None


def test_main_factory_delegates_to_browser_publisher(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "browser_state_dir", str(tmp_path))
    # Even without a saved session, the factory should return a
    # BoostyPublisher (not DryRun). The publish call itself will fail with
    # 'no saved browser session' — tested below.
    pub = get_publisher("boosty")
    assert isinstance(pub, BoostyPublisher)


def test_publish_without_playwright_returns_install_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When Playwright isn't installed, return an actionable install hint."""

    from app.modules import browser_publishers

    monkeypatch.setattr(settings, "browser_state_dir", str(tmp_path))
    monkeypatch.setattr(browser_publishers, "_playwright_available", lambda: False)
    pub = BoostyPublisher()
    result = pub.publish_article(title="Hello", content="Body", meta={})
    assert result.success is False
    assert result.error is not None
    assert "playwright not installed" in result.error


def test_publish_without_session_returns_login_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With Playwright installed but no saved session, direct operator to run the login script."""

    from app.modules import browser_publishers

    monkeypatch.setattr(settings, "browser_state_dir", str(tmp_path))
    monkeypatch.setattr(browser_publishers, "_playwright_available", lambda: True)
    pub = BoostyPublisher()
    result = pub.publish_article(title="Hello", content="Body", meta={})
    assert result.success is False
    assert result.error is not None
    assert "no saved browser session" in result.error
    assert "browser_login" in result.error


def test_kwork_rejects_articles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "browser_state_dir", str(tmp_path))
    pub = KworkPublisher()
    result = pub.publish_article(title="X", content="Y", meta={})
    assert result.success is False
    assert result.error is not None
    assert "publish_product" in result.error


def test_available_browser_publishers_reports_session_presence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "browser_state_dir", str(tmp_path))
    out = available_browser_publishers()
    assert set(out.keys()) >= {"boosty", "kwork", "advego_store"}
    assert all(v is False for v in out.values())

    # Simulate a saved session for boosty
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "boosty.json").write_text('{"cookies": []}')
    out = available_browser_publishers()
    assert out["boosty"] is True
    assert out["kwork"] is False


def test_browser_publishers_flags_appear_in_available_publishers_map(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.modules.publisher import available_publishers

    monkeypatch.setattr(settings, "browser_state_dir", str(tmp_path))
    out = available_publishers()
    # Should gain the three browser-publisher keys even if none are logged in.
    assert "boosty" in out
    assert "kwork" in out
    assert "advego_store" in out
    assert out["boosty"] is False


def test_rate_limiter_knows_about_browser_publishers() -> None:
    """Browser publishers must have conservative daily caps."""

    from app.modules.publish_limits import _RISKY_DEFAULTS

    assert _RISKY_DEFAULTS["boosty"] <= 5
    assert _RISKY_DEFAULTS["kwork"] <= 5
    assert _RISKY_DEFAULTS["advego_store"] <= 3
