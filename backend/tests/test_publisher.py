from __future__ import annotations

from typing import Any

import httpx
import pytest

from app.core import config
from app.modules.publisher import (
    DevtoPublisher,
    DigisellerPublisher,
    DryRunPublisher,
    EtsyPublisher,
    GhostPublisher,
    GumroadPublisher,
    HashnodePublisher,
    PayhipPublisher,
    TelegramChannelPublisher,
    WordpressPublisher,
    available_publishers,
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


def test_gumroad_publish_product_sends_price_in_cents(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = _mock_httpx(
        monkeypatch,
        response_json={"success": True, "product": {"id": "abc", "short_url": "https://gum.co/abc"}},
    )
    pub = GumroadPublisher(access_token="tok")
    res = pub.publish_product(title="Guide", description="d", files=[], meta={"price": 9.9})
    assert res.success is True
    assert res.external_id == "abc"
    assert res.url == "https://gum.co/abc"
    call = captured[0]
    assert call["url"].endswith("/v2/products")
    assert call["data"]["price"] == 990
    assert call["data"]["access_token"] == "tok"


def test_gumroad_rejects_articles() -> None:
    res = GumroadPublisher(access_token="t").publish_article(title="t", content="c", meta={})
    assert res.success is False


def test_payhip_publish_product_sends_draft(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = _mock_httpx(monkeypatch, response_json={"id": "p123", "link": "https://payhip.com/b/p123"})
    pub = PayhipPublisher(api_key="k")
    res = pub.publish_product(title="Guide", description="d", files=[], meta={"price": 19.9})
    assert res.success is True
    assert res.external_id == "p123"
    call = captured[0]
    assert call["url"].endswith("/v2/product")
    assert call["json"]["is_enabled"] is False
    assert call["headers"]["Payhip-Api-Key"] == "k"


def test_digiseller_auth_and_create(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = _mock_httpx(
        monkeypatch,
        response_json={"token": "xyz", "content": {"product_id": 77}},
    )
    pub = DigisellerPublisher(api_key="secret", seller_id="999")
    res = pub.publish_product(title="Гайд", description="описание", files=[], meta={"price": 499})
    assert res.success is True
    assert res.external_id == "77"
    assert "digiseller.market" in res.url
    assert len(captured) == 2
    assert "/apilogin" in captured[0]["url"]
    assert "/product/create" in captured[1]["url"]


def test_devto_publish_article_creates_unpublished(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = _mock_httpx(
        monkeypatch,
        response_json={"id": 555, "url": "https://dev.to/bob/guide-555"},
    )
    pub = DevtoPublisher(api_key="k")
    res = pub.publish_article(
        title="Guide",
        content="# hi",
        meta={"keywords": ["Crypto", "bitcoin investing"], "meta_description": "hello"},
    )
    assert res.success is True
    assert res.external_id == "555"
    call = captured[0]
    assert call["url"].endswith("/articles")
    assert call["json"]["article"]["published"] is False
    assert call["json"]["article"]["tags"] == ["crypto", "bitcoininvesting"]
    assert call["headers"]["api-key"] == "k"


def test_devto_rejects_products() -> None:
    res = DevtoPublisher(api_key="t").publish_product(title="t", description="d", files=[], meta={})
    assert res.success is False


def test_available_publishers_reflects_new_platforms(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config.settings, "gumroad_access_token", "g")
    monkeypatch.setattr(config.settings, "payhip_api_key", "p")
    monkeypatch.setattr(config.settings, "digiseller_api_key", "d")
    monkeypatch.setattr(config.settings, "digiseller_seller_id", "1")
    monkeypatch.setattr(config.settings, "devto_api_key", "dv")
    out = available_publishers()
    assert out["gumroad"] is True
    assert out["payhip"] is True
    assert out["digiseller"] is True
    assert out["devto"] is True


def test_factory_new_publishers_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config.settings, "gumroad_access_token", "g")
    monkeypatch.setattr(config.settings, "payhip_api_key", "p")
    monkeypatch.setattr(config.settings, "digiseller_api_key", "d")
    monkeypatch.setattr(config.settings, "digiseller_seller_id", "1")
    monkeypatch.setattr(config.settings, "devto_api_key", "dv")
    assert get_publisher("gumroad").platform == "gumroad"
    assert get_publisher("payhip").platform == "payhip"
    assert get_publisher("digiseller").platform == "digiseller"
    assert get_publisher("devto").platform == "devto"


def test_hashnode_publish_article_sends_graphql(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = _mock_httpx(
        monkeypatch,
        response_json={"data": {"createDraft": {"draft": {"id": "dft123", "slug": "hi"}}}},
    )
    pub = HashnodePublisher(api_key="tok", publication_id="pub1")
    res = pub.publish_article(
        title="Hi",
        content="# hi",
        meta={"keywords": ["Bitcoin", "crypto trading"], "meta_description": "lead"},
    )
    assert res.success is True
    assert res.external_id == "dft123"
    assert "hashnode.com/draft/dft123" in res.url
    call = captured[0]
    assert call["url"] == "https://gql.hashnode.com"
    assert "createDraft" in call["json"]["query"]
    assert call["json"]["variables"]["input"]["publicationId"] == "pub1"
    assert call["json"]["variables"]["input"]["subtitle"] == "lead"
    tags = call["json"]["variables"]["input"]["tags"]
    assert {"slug": "bitcoin", "name": "Bitcoin"} in tags
    assert call["headers"]["Authorization"] == "tok"


def test_hashnode_surfaces_graphql_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_httpx(monkeypatch, response_json={"errors": [{"message": "bad token"}]})
    res = HashnodePublisher(api_key="k", publication_id="p").publish_article(
        title="t", content="c", meta={}
    )
    assert res.success is False
    assert "bad token" in res.error


def test_ghost_rejects_malformed_key() -> None:
    with pytest.raises(ValueError):
        GhostPublisher(base_url="https://blog.example", admin_api_key="not-a-key")


def test_ghost_publish_article_builds_jwt_and_posts(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = _mock_httpx(
        monkeypatch,
        response_json={
            "posts": [{"id": "p_1", "url": "https://blog.example/p/hello/", "status": "draft"}]
        },
    )
    # 32-byte hex secret
    secret_hex = "a" * 64
    pub = GhostPublisher(
        base_url="https://blog.example", admin_api_key=f"key123:{secret_hex}"
    )
    res = pub.publish_article(
        title="Hello",
        content="<p>hi</p>",
        meta={"meta_description": "lead", "keywords": ["alpha", "beta"]},
    )
    assert res.success is True
    assert res.external_id == "p_1"
    assert res.url == "https://blog.example/p/hello/"
    call = captured[0]
    assert "/ghost/api/admin/posts/" in call["url"]
    assert call["json"]["posts"][0]["status"] == "draft"
    assert call["json"]["posts"][0]["custom_excerpt"] == "lead"
    assert call["json"]["posts"][0]["tags"] == [{"name": "alpha"}, {"name": "beta"}]
    auth = call["headers"]["Authorization"]
    assert auth.startswith("Ghost ")
    # JWT structure: header.payload.signature
    assert auth.count(".") == 2


def test_telegram_channel_publish_article_sends_message(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = _mock_httpx(
        monkeypatch,
        response_json={
            "ok": True,
            "result": {"message_id": 42, "chat": {"username": "mychan"}},
        },
    )
    pub = TelegramChannelPublisher(bot_token="btok", channel_id="-1001234567890")
    res = pub.publish_article(
        title="Hi",
        content="first paragraph\n\nsecond paragraph",
        meta={"url": "https://example.com/article/42"},
    )
    assert res.success is True
    assert res.external_id == "42"
    assert res.url == "https://t.me/mychan/42"
    assert res.needs_manual_review is False
    call = captured[0]
    assert call["url"] == "https://api.telegram.org/botbtok/sendMessage"
    assert call["json"]["chat_id"] == "-1001234567890"
    assert call["json"]["parse_mode"] == "HTML"
    assert "<b>Hi</b>" in call["json"]["text"]
    assert "first paragraph" in call["json"]["text"]
    assert "https://example.com/article/42" in call["json"]["text"]


def test_telegram_channel_product_reuses_article_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_httpx(
        monkeypatch,
        response_json={"ok": True, "result": {"message_id": 7, "chat": {"username": "mychan"}}},
    )
    pub = TelegramChannelPublisher(bot_token="btok", channel_id="-1009")
    res = pub.publish_product(
        title="Guide",
        description="checklist description",
        files=[],
        meta={"url": "https://gumroad.com/l/abc"},
    )
    assert res.success is True
    assert res.external_id == "7"


def test_factory_new_content_publishers_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config.settings, "hashnode_api_key", "k")
    monkeypatch.setattr(config.settings, "hashnode_publication_id", "p")
    monkeypatch.setattr(config.settings, "ghost_url", "https://blog.example")
    monkeypatch.setattr(config.settings, "ghost_admin_api_key", f"kid:{'b' * 64}")
    monkeypatch.setattr(config.settings, "telegram_bot_token", "bt")
    monkeypatch.setattr(config.settings, "telegram_channel_id", "-1001")
    assert get_publisher("hashnode").platform == "hashnode"
    assert get_publisher("ghost").platform == "ghost"
    assert get_publisher("telegram_channel").platform == "telegram_channel"


def test_factory_ghost_invalid_key_falls_back_to_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config.settings, "ghost_url", "https://blog.example")
    monkeypatch.setattr(config.settings, "ghost_admin_api_key", "bogus")
    assert get_publisher("ghost").platform == "dry_run"


def test_available_publishers_reflects_content_platforms(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config.settings, "hashnode_api_key", "k")
    monkeypatch.setattr(config.settings, "hashnode_publication_id", "p")
    monkeypatch.setattr(config.settings, "ghost_url", "https://blog.example")
    monkeypatch.setattr(config.settings, "ghost_admin_api_key", "kid:ff")
    monkeypatch.setattr(config.settings, "telegram_bot_token", "bt")
    monkeypatch.setattr(config.settings, "telegram_channel_id", "-1001")
    out = available_publishers()
    assert out["hashnode"] is True
    assert out["ghost"] is True
    assert out["telegram_channel"] is True
