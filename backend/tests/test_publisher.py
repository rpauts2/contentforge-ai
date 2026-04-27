from __future__ import annotations

from typing import Any

import httpx
import pytest

from app.core import config
from app.modules.publisher import (
    DryRunPublisher,
    EtsyPublisher,
    WordpressPublisher,
    get_publisher,
)


def test_dry_run_article() -> None:
    res = DryRunPublisher().publish_article(title="t", content="c", meta={})
    assert res.success is True
    assert res.platform == "dry_run"
    assert res.needs_manual_review is True


def test_dry_run_product() -> None:
    res = DryRunPublisher().publish_product(title="t", description="d", files=[], meta={})
    assert res.success is True
    assert res.platform == "dry_run"
    assert res.needs_manual_review is True


def test_factory_returns_dry_run_when_creds_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config.settings, "wordpress_url", "")
    monkeypatch.setattr(config.settings, "etsy_access_token", "")
    assert get_publisher("wordpress").platform == "dry_run"
    assert get_publisher("etsy").platform == "dry_run"
    assert get_publisher("unknown").platform == "dry_run"


def test_factory_wordpress_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config.settings, "wordpress_url", "https://example.com")
    monkeypatch.setattr(config.settings, "wordpress_username", "bob")
    monkeypatch.setattr(config.settings, "wordpress_app_password", "abcd efgh")
    pub = get_publisher("wordpress")
    assert pub.platform == "wordpress"


def test_factory_etsy_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config.settings, "etsy_api_key", "k")
    monkeypatch.setattr(config.settings, "etsy_access_token", "t")
    monkeypatch.setattr(config.settings, "etsy_shop_id", "12345")
    pub = get_publisher("etsy")
    assert pub.platform == "etsy"


def _mock_httpx(monkeypatch: pytest.MonkeyPatch, *, response_json: dict, status: int = 201) -> list[dict]:
    """Patch httpx.Client to capture and return canned response. Returns list of captured calls."""
    captured: list[dict] = []

    class _MockResponse:
        def __init__(self, data: Any, status_code: int) -> None:
            self._data = data
            self.status_code = status_code

        def json(self) -> Any:
            return self._data

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise httpx.HTTPStatusError(
                    "fail", request=httpx.Request("POST", "http://x"), response=self  # type: ignore[arg-type]
                )

    class _MockClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> _MockClient:
            return self

        def __exit__(self, *args: Any) -> None:
            pass

        def post(self, url: str, **kwargs: Any) -> _MockResponse:
            captured.append({"url": url, **kwargs})
            return _MockResponse(response_json, status)

    monkeypatch.setattr("app.modules.publisher.httpx.Client", _MockClient)
    return captured


def test_wordpress_publish_article_posts_draft(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = _mock_httpx(monkeypatch, response_json={"id": 42, "link": "https://example.com/?p=42"})
    pub = WordpressPublisher(base_url="https://example.com", username="bob", app_password="abcd efgh")
    res = pub.publish_article(title="Hi", content="<p>Hello</p>", meta={"meta_description": "x"})
    assert res.success is True
    assert res.external_id == "42"
    assert res.url == "https://example.com/?p=42"
    assert res.needs_manual_review is True
    assert len(captured) == 1
    call = captured[0]
    assert call["url"].endswith("/wp-json/wp/v2/posts")
    assert call["json"]["status"] == "draft"
    assert call["json"]["title"] == "Hi"
    assert "Authorization" in call["headers"]


def test_wordpress_publish_article_handles_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_httpx(monkeypatch, response_json={"code": "err"}, status=500)
    pub = WordpressPublisher(base_url="https://example.com", username="bob", app_password="pw")
    res = pub.publish_article(title="T", content="C", meta={})
    assert res.success is False
    assert res.error
    assert res.platform == "wordpress"


def test_etsy_publish_product_creates_draft(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = _mock_httpx(monkeypatch, response_json={"listing_id": 9999})
    pub = EtsyPublisher(api_key="k", access_token="t", shop_id="123")
    res = pub.publish_product(
        title="Guide",
        description="desc",
        files=["a.pdf"],
        meta={"price_usd": 9.99, "tags": ["a", "b"]},
    )
    assert res.success is True
    assert res.external_id == "9999"
    assert res.url == "https://www.etsy.com/listing/9999"
    assert res.needs_manual_review is True
    assert len(captured) == 1
    call = captured[0]
    assert "/application/shops/123/listings" in call["url"]
    assert call["data"]["state"] == "draft"
    assert call["data"]["price"] == "9.99"
    assert call["data"]["title"] == "Guide"


def test_etsy_publish_article_returns_error() -> None:
    pub = EtsyPublisher(api_key="k", access_token="t", shop_id="123")
    res = pub.publish_article(title="t", content="c", meta={})
    assert res.success is False
    assert "articles" in res.error.lower()
