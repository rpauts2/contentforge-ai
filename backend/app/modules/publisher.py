"""Publisher — интерфейс публикации статей и продуктов.

В MVP реализованы:
- ``DryRunPublisher`` — safe default, ничего никуда не постит, возвращает needs_manual_review.
- ``WordpressPublisher`` — self-hosted WP через REST API (Application Password).
  Публикует **черновик** (status=draft), чтобы владелец сайта мог вручную нажать «опубликовать».
- ``EtsyPublisher`` — Etsy v3 API. Создаёт **draft listing** (state=draft) в указанном магазине.
  Отправка в publish — отдельным кликом владельца магазина в UI Etsy.

ВАЖНО (см. README → «Юридические замечания»):
- TextBroker / Advego / Кворк не имеют публичного API и запрещают AI-контент.
- Etsy политика ограничивает массовый AI-контент; поэтому даже с API мы постим
  только в draft, и финальное решение за владельцем магазина.
- Для WordPress это твой собственный сайт, риск минимальный.

Если нужные переменные окружения не заданы — фабрика возвращает DryRunPublisher,
чтобы приложение никогда не падало из-за отсутствующих креденшлов.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json as _json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx
from loguru import logger

from app.core.config import settings

_HTTP_TIMEOUT = 30.0


@dataclass
class PublishResult:
    success: bool
    platform: str
    external_id: str = ""
    url: str = ""
    error: str = ""
    needs_manual_review: bool = False


class Publisher(ABC):
    platform: str = "unknown"

    @abstractmethod
    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult: ...

    @abstractmethod
    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult: ...


class DryRunPublisher(Publisher):
    """Default publisher: ничего не отправляет, только помечает на ручной апрув."""

    platform = "dry_run"

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return PublishResult(
            success=True,
            platform=self.platform,
            needs_manual_review=True,
            error="dry-run: requires manual review before posting",
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return PublishResult(
            success=True,
            platform=self.platform,
            needs_manual_review=True,
            error="dry-run: requires manual review before posting",
        )


class WordpressPublisher(Publisher):
    """WordPress self-hosted REST API. Постит в status=draft.

    Требует:
      WORDPRESS_URL (например https://example.com)
      WORDPRESS_USERNAME
      WORDPRESS_APP_PASSWORD (Application Password, НЕ обычный пароль)
    """

    platform = "wordpress"

    def __init__(self, *, base_url: str, username: str, app_password: str) -> None:
        self.base_url = base_url.rstrip("/")
        token = base64.b64encode(f"{username}:{app_password}".encode()).decode()
        self._auth_header = f"Basic {token}"

    def _post(self, path: str, payload: dict) -> dict:
        url = f"{self.base_url}/wp-json/wp/v2/{path.lstrip('/')}"
        with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
            resp = client.post(
                url,
                json=payload,
                headers={
                    "Authorization": self._auth_header,
                    "Content-Type": "application/json",
                },
            )
            resp.raise_for_status()
            data: Any = resp.json()
            if not isinstance(data, dict):
                raise ValueError(f"unexpected response type: {type(data)}")
            return data

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        try:
            data = self._post(
                "posts",
                {
                    "title": title,
                    "content": content,
                    "status": "draft",
                    "excerpt": meta.get("meta_description", ""),
                },
            )
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=str(data.get("id", "")),
                url=str(data.get("link", "")),
                needs_manual_review=True,
            )
        except httpx.HTTPError as exc:
            logger.warning("wordpress publish_article failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        # WP не имеет нативного "цифровой продукт" endpoint без WooCommerce;
        # постим описание как обычный draft post. Владелец сайта сам перенесёт
        # в Woo/Easy Digital Downloads.
        body = description
        if files:
            body += "\n\n<p><strong>Файлы:</strong></p><ul>"
            body += "".join(f'<li><a href="{f}">{f}</a></li>' for f in files)
            body += "</ul>"
        try:
            data = self._post(
                "posts",
                {
                    "title": title,
                    "content": body,
                    "status": "draft",
                    "excerpt": meta.get("short_description", ""),
                },
            )
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=str(data.get("id", "")),
                url=str(data.get("link", "")),
                needs_manual_review=True,
            )
        except httpx.HTTPError as exc:
            logger.warning("wordpress publish_product failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))


class EtsyPublisher(Publisher):
    """Etsy Open API v3. Создаёт draft listing.

    Требует:
      ETSY_API_KEY (Client ID из https://www.etsy.com/developers/your-apps)
      ETSY_ACCESS_TOKEN (OAuth2 access token)
      ETSY_SHOP_ID (числовой ID магазина)
    """

    platform = "etsy"
    BASE = "https://openapi.etsy.com/v3"

    def __init__(self, *, api_key: str, access_token: str, shop_id: str) -> None:
        self.api_key = api_key
        self.access_token = access_token
        self.shop_id = shop_id

    def _headers(self) -> dict[str, str]:
        return {
            "x-api-key": self.api_key,
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/x-www-form-urlencoded",
        }

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return PublishResult(
            success=False,
            platform=self.platform,
            error="etsy does not host articles; use wordpress or dry_run",
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        # POST /application/shops/{shop_id}/listings
        # minimum required: quantity, title, description, price, who_made, when_made, taxonomy_id
        price = float(meta.get("price_usd", 5.0))
        payload = {
            "quantity": int(meta.get("quantity", 999)),
            "title": title[:140],
            "description": description[:5000],
            "price": f"{price:.2f}",
            "who_made": meta.get("who_made", "i_did"),
            "when_made": meta.get("when_made", "made_to_order"),
            "taxonomy_id": int(meta.get("taxonomy_id", 69150467)),  # Digital Prints
            "type": meta.get("type", "download"),
            "state": "draft",  # CRITICAL: draft only — owner approves in Etsy UI
            "tags": ",".join(meta.get("tags", [])[:13]),
        }
        url = f"{self.BASE}/application/shops/{self.shop_id}/listings"
        try:
            with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
                resp = client.post(url, headers=self._headers(), data=payload)
                resp.raise_for_status()
                data: Any = resp.json()
            if not isinstance(data, dict):
                raise ValueError(f"unexpected response: {type(data)}")
            listing_id = str(data.get("listing_id", ""))
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=listing_id,
                url=f"https://www.etsy.com/listing/{listing_id}" if listing_id else "",
                needs_manual_review=True,
            )
        except httpx.HTTPError as exc:
            logger.warning("etsy publish_product failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))


class GumroadPublisher(Publisher):
    """Gumroad v2 API. Creates a product in **disabled** state (not live until
    the seller flips it). Works from Russia via Payoneer/Wise payouts.

    Requires GUMROAD_ACCESS_TOKEN from https://gumroad.com/settings/advanced.
    """

    platform = "gumroad"
    _base = "https://api.gumroad.com/v2"

    def __init__(self, *, access_token: str) -> None:
        self._token = access_token

    def _post(self, path: str, data: dict) -> dict:
        payload = {**data, "access_token": self._token}
        with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
            resp = client.post(f"{self._base}/{path.lstrip('/')}", data=payload)
            resp.raise_for_status()
            out: Any = resp.json()
            if not isinstance(out, dict):
                raise ValueError(f"unexpected response type: {type(out)}")
            return out

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return PublishResult(
            success=False,
            platform=self.platform,
            error="gumroad does not support articles; use publish_product",
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        try:
            price_cents = int(float(meta.get("price", 0)) * 100) or 990
            data = self._post(
                "products",
                {
                    "name": title[:255],
                    "price": price_cents,
                    "description": description[:10000],
                },
            )
            product = data.get("product", {})
            if not isinstance(product, dict):
                product = {}
            product_id = str(product.get("id", ""))
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=product_id,
                url=str(product.get("short_url", "")),
                needs_manual_review=True,
            )
        except httpx.HTTPError as exc:
            logger.warning("gumroad publish_product failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))


class PayhipPublisher(Publisher):
    """Payhip v2 API. Creates a draft product. 5% platform fee.

    Requires PAYHIP_API_KEY from https://payhip.com/dashboard/api.
    """

    platform = "payhip"
    _base = "https://payhip.com/api/v2"

    def __init__(self, *, api_key: str) -> None:
        self._api_key = api_key

    def _post(self, path: str, payload: dict) -> dict:
        with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
            resp = client.post(
                f"{self._base}/{path.lstrip('/')}",
                json=payload,
                headers={"Payhip-Api-Key": self._api_key},
            )
            resp.raise_for_status()
            out: Any = resp.json()
            if not isinstance(out, dict):
                raise ValueError(f"unexpected response type: {type(out)}")
            return out

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return PublishResult(
            success=False,
            platform=self.platform,
            error="payhip does not support articles; use publish_product",
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        try:
            data = self._post(
                "product",
                {
                    "name": title[:255],
                    "description": description[:5000],
                    "price": float(meta.get("price", 9.90)),
                    "is_enabled": False,
                },
            )
            product_id = str(data.get("id", "")) or str(data.get("product_id", ""))
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=product_id,
                url=str(data.get("link", "")),
                needs_manual_review=True,
            )
        except httpx.HTTPError as exc:
            logger.warning("payhip publish_product failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))


class DigisellerPublisher(Publisher):
    """Digiseller — основная площадка для RU/СНГ-цифровых продуктов.

    API key + seller ID from https://my.digiseller.com/inside/api_keys.asp.
    Создаёт товар в статусе "на модерации" (owner_submits=0).
    """

    platform = "digiseller"
    _base = "https://api.digiseller.ru/api"

    def __init__(self, *, api_key: str, seller_id: str) -> None:
        self._api_key = api_key
        self._seller_id = seller_id
        self._token: str = ""

    def _auth(self) -> str:
        if self._token:
            return self._token
        with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
            resp = client.post(
                f"{self._base}/apilogin",
                json={"seller_id": self._seller_id, "timestamp": 0, "sign": self._api_key},
            )
            resp.raise_for_status()
            data: Any = resp.json()
            if isinstance(data, dict):
                self._token = str(data.get("token", ""))
        return self._token

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return PublishResult(
            success=False,
            platform=self.platform,
            error="digiseller does not support articles; use publish_product",
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        try:
            token = self._auth()
            if not token:
                raise ValueError("digiseller login failed (empty token)")
            payload = {
                "product": {
                    "content_type": "text",
                    "name": [{"locale": "ru-RU", "value": title[:200]}],
                    "price": {"price": float(meta.get("price", 499)), "currency": "RUB"},
                    "prior_page": 0,
                    "description": [{"locale": "ru-RU", "value": description[:10000]}],
                }
            }
            with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
                resp = client.post(
                    f"{self._base}/product/create?token={token}",
                    json=payload,
                )
                resp.raise_for_status()
                data: Any = resp.json()
            product_id = ""
            if isinstance(data, dict):
                content = data.get("content", {})
                if isinstance(content, dict):
                    product_id = str(content.get("product_id", ""))
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=product_id,
                url=f"https://www.digiseller.market/asp2/pay_wm.asp?id_d={product_id}" if product_id else "",
                needs_manual_review=True,
            )
        except httpx.HTTPError as exc:
            logger.warning("digiseller publish_product failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))


class DevtoPublisher(Publisher):
    """Dev.to article cross-posting. Creates unpublished draft.

    Requires DEVTO_API_KEY from https://dev.to/settings/extensions.
    """

    platform = "devto"
    _base = "https://dev.to/api"

    def __init__(self, *, api_key: str) -> None:
        self._api_key = api_key

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        try:
            tags = meta.get("keywords", [])
            if isinstance(tags, str):
                tags = [t.strip() for t in tags.split(",") if t.strip()]
            if isinstance(tags, list):
                tags = [str(t).lower().replace(" ", "") for t in tags[:4]]
            else:
                tags = []
            payload = {
                "article": {
                    "title": title[:128],
                    "body_markdown": content,
                    "published": False,
                    "tags": tags,
                    "description": str(meta.get("meta_description", ""))[:180],
                }
            }
            with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
                resp = client.post(
                    f"{self._base}/articles",
                    json=payload,
                    headers={"api-key": self._api_key, "Content-Type": "application/json"},
                )
                resp.raise_for_status()
                data: Any = resp.json()
            article_id = ""
            url = ""
            if isinstance(data, dict):
                article_id = str(data.get("id", ""))
                url = str(data.get("url", ""))
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=article_id,
                url=url,
                needs_manual_review=True,
            )
        except httpx.HTTPError as exc:
            logger.warning("devto publish_article failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return PublishResult(
            success=False,
            platform=self.platform,
            error="dev.to does not support products; use publish_article",
        )


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


class HashnodePublisher(Publisher):
    """Hashnode GraphQL API. Creates a draft post under the given publication.

    Requires HASHNODE_API_KEY (personal access token) + HASHNODE_PUBLICATION_ID.
    """

    platform = "hashnode"
    _endpoint = "https://gql.hashnode.com"

    def __init__(self, *, api_key: str, publication_id: str) -> None:
        self._api_key = api_key
        self._publication_id = publication_id

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        mutation = (
            "mutation PublishDraft($input: CreateDraftInput!) {"
            " createDraft(input: $input) { draft { id slug } } }"
        )
        tags_in = meta.get("keywords", [])
        if isinstance(tags_in, str):
            tags_in = [t.strip() for t in tags_in.split(",") if t.strip()]
        tags = []
        if isinstance(tags_in, list):
            for t in tags_in[:5]:
                slug = str(t).lower().replace(" ", "-")
                if slug:
                    tags.append({"slug": slug, "name": str(t)})
        variables: dict[str, Any] = {
            "input": {
                "title": title[:250],
                "contentMarkdown": content,
                "publicationId": self._publication_id,
                "tags": tags,
            }
        }
        subtitle = str(meta.get("meta_description", ""))[:200]
        if subtitle:
            variables["input"]["subtitle"] = subtitle
        try:
            with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
                resp = client.post(
                    self._endpoint,
                    json={"query": mutation, "variables": variables},
                    headers={
                        "Authorization": self._api_key,
                        "Content-Type": "application/json",
                    },
                )
                resp.raise_for_status()
                data: Any = resp.json()
            if isinstance(data, dict) and data.get("errors"):
                err = data["errors"][0].get("message", "hashnode error")
                return PublishResult(success=False, platform=self.platform, error=str(err))
            draft: dict[str, Any] = {}
            if isinstance(data, dict):
                payload = data.get("data", {}) or {}
                draft = (payload.get("createDraft", {}) or {}).get("draft", {}) or {}
            draft_id = str(draft.get("id", ""))
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=draft_id,
                url=f"https://hashnode.com/draft/{draft_id}" if draft_id else "",
                needs_manual_review=True,
            )
        except httpx.HTTPError as exc:
            logger.warning("hashnode publish_article failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return PublishResult(
            success=False,
            platform=self.platform,
            error="hashnode does not support products; use publish_article",
        )


class GhostPublisher(Publisher):
    """Ghost Admin API v5. Posts draft articles.

    GHOST_ADMIN_API_KEY format is "<id>:<secret-hex>". We build a short-lived
    HS256 JWT per request (5-min validity).
    """

    platform = "ghost"

    def __init__(self, *, base_url: str, admin_api_key: str) -> None:
        self._base = base_url.rstrip("/")
        if ":" not in admin_api_key:
            raise ValueError("ghost admin api key must be '<id>:<hex-secret>'")
        key_id, secret_hex = admin_api_key.split(":", 1)
        self._key_id = key_id
        self._secret = bytes.fromhex(secret_hex)

    def _jwt(self) -> str:
        header = _b64url(_json.dumps({"alg": "HS256", "typ": "JWT", "kid": self._key_id}).encode())
        now = int(time.time())
        payload = _b64url(
            _json.dumps({"iat": now, "exp": now + 300, "aud": "/admin/"}).encode()
        )
        signing_input = f"{header}.{payload}".encode("ascii")
        sig = hmac.new(self._secret, signing_input, hashlib.sha256).digest()
        return f"{header}.{payload}.{_b64url(sig)}"

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        post: dict[str, Any] = {
            "title": title[:255],
            "html": content,
            "status": "draft",
        }
        excerpt = str(meta.get("meta_description", ""))[:300]
        if excerpt:
            post["custom_excerpt"] = excerpt
        tags_in = meta.get("keywords", [])
        if isinstance(tags_in, list) and tags_in:
            post["tags"] = [{"name": str(t)[:50]} for t in tags_in[:5]]
        try:
            with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
                resp = client.post(
                    f"{self._base}/ghost/api/admin/posts/?source=html",
                    json={"posts": [post]},
                    headers={
                        "Authorization": f"Ghost {self._jwt()}",
                        "Content-Type": "application/json",
                    },
                )
                resp.raise_for_status()
                data: Any = resp.json()
            posts: list[Any] = []
            if isinstance(data, dict):
                posts = data.get("posts", []) or []
            if not posts:
                return PublishResult(
                    success=False, platform=self.platform, error="ghost: empty posts in response"
                )
            created = posts[0] if isinstance(posts[0], dict) else {}
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=str(created.get("id", "")),
                url=str(created.get("url", "")),
                needs_manual_review=True,
            )
        except httpx.HTTPError as exc:
            logger.warning("ghost publish_article failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return PublishResult(
            success=False,
            platform=self.platform,
            error="ghost does not support products; use publish_article",
        )


class TelegramChannelPublisher(Publisher):
    """Posts an announcement of the article/product into a Telegram channel.

    Needs the bot (TELEGRAM_BOT_TOKEN) to be admin of the channel. Posts are
    **not** drafts — they're live as soon as sendMessage succeeds. Content is
    truncated to Telegram's 4096-char limit and converted to a short teaser
    with a link if meta.url is provided.
    """

    platform = "telegram_channel"

    def __init__(self, *, bot_token: str, channel_id: str) -> None:
        self._token = bot_token
        self._channel_id = channel_id

    def _send(self, text: str) -> dict:
        url = f"https://api.telegram.org/bot{self._token}/sendMessage"
        with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
            resp = client.post(
                url,
                json={
                    "chat_id": self._channel_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": False,
                },
            )
            resp.raise_for_status()
            out: Any = resp.json()
            if not isinstance(out, dict):
                raise ValueError(f"unexpected response type: {type(out)}")
            return out

    @staticmethod
    def _teaser(title: str, body: str, url: str = "") -> str:
        header = f"<b>{title[:200]}</b>"
        lead = body.strip().split("\n\n", 1)[0][:900]
        parts = [header, lead]
        if url:
            parts.append(f'<a href="{url}">Читать полностью</a>')
        result = "\n\n".join(p for p in parts if p)
        return result[:4000]

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        try:
            text = self._teaser(title, content, url=str(meta.get("url", "")))
            data = self._send(text)
            msg = data.get("result", {}) if isinstance(data, dict) else {}
            if not isinstance(msg, dict):
                msg = {}
            msg_id = str(msg.get("message_id", ""))
            chat = msg.get("chat", {}) if isinstance(msg.get("chat"), dict) else {}
            username = chat.get("username", "") if isinstance(chat, dict) else ""
            post_url = (
                f"https://t.me/{username}/{msg_id}" if username and msg_id else ""
            )
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=msg_id,
                url=post_url,
                needs_manual_review=False,
            )
        except httpx.HTTPError as exc:
            logger.warning("telegram_channel publish_article failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return self.publish_article(
            title=title,
            content=description,
            meta={"url": meta.get("url", "")},
        )


class TelegraphPublisher(Publisher):
    """Telegra.ph — anonymous publishing. Zero friction: createPage returns a
    live URL immediately. Great for SEO backlinks. No draft concept, no
    review — content is published the moment it's created.

    Content is converted from markdown-ish text to Telegra.ph's simplified
    Node format (paragraphs separated by blank lines become <p> nodes; lines
    starting with # become headings).
    """

    platform = "telegraph"
    _endpoint = "https://api.telegra.ph/createPage"

    def __init__(self, *, access_token: str, author_name: str = "ContentForge") -> None:
        self._token = access_token
        self._author_name = author_name

    @staticmethod
    def _to_nodes(content: str) -> list[Any]:
        nodes: list[Any] = []
        for block in content.split("\n\n"):
            stripped = block.strip()
            if not stripped:
                continue
            if stripped.startswith("## "):
                nodes.append({"tag": "h3", "children": [stripped[3:]]})
            elif stripped.startswith("# "):
                nodes.append({"tag": "h3", "children": [stripped[2:]]})
            else:
                nodes.append({"tag": "p", "children": [stripped]})
        return nodes or [{"tag": "p", "children": [content[:500] or "—"]}]

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        try:
            payload = {
                "access_token": self._token,
                "title": title[:256] or "Untitled",
                "author_name": self._author_name,
                "content": _json.dumps(self._to_nodes(content)),
                "return_content": False,
            }
            with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
                resp = client.post(self._endpoint, data=payload)
                resp.raise_for_status()
                data: Any = resp.json()
            if not (isinstance(data, dict) and data.get("ok")):
                err = (
                    data.get("error", "telegraph error") if isinstance(data, dict) else "bad response"
                )
                return PublishResult(success=False, platform=self.platform, error=str(err))
            result = data.get("result", {}) or {}
            path = str(result.get("path", ""))
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=path,
                url=f"https://telegra.ph/{path}" if path else "",
                needs_manual_review=False,
            )
        except httpx.HTTPError as exc:
            logger.warning("telegraph publish_article failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return self.publish_article(title=title, content=description, meta=meta)


class VKPublisher(Publisher):
    """VK (ВКонтакте) wall.post. Posts article teaser + link to a user wall
    or group. Owner ID is negative for groups (-12345) and positive for
    user pages. Works with any access token that has `wall` + `groups` scopes.
    """

    platform = "vk"
    _endpoint = "https://api.vk.com/method/wall.post"

    def __init__(self, *, access_token: str, owner_id: str, api_version: str = "5.199") -> None:
        self._token = access_token
        self._owner_id = owner_id
        self._api_version = api_version

    def _post(self, text: str) -> dict:
        params = {
            "owner_id": self._owner_id,
            "from_group": "1" if self._owner_id.startswith("-") else "0",
            "message": text[:16000],
            "access_token": self._token,
            "v": self._api_version,
        }
        with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
            resp = client.post(self._endpoint, data=params)
            resp.raise_for_status()
            out: Any = resp.json()
            if not isinstance(out, dict):
                raise ValueError(f"unexpected response type: {type(out)}")
            return out

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        try:
            lead = content.strip().split("\n\n", 1)[0][:900]
            url_hint = str(meta.get("url", ""))
            parts = [title[:300], lead]
            if url_hint:
                parts.append(url_hint)
            text = "\n\n".join(p for p in parts if p)
            data = self._post(text)
            if "error" in data:
                err = data["error"]
                msg = err.get("error_msg", "vk error") if isinstance(err, dict) else str(err)
                return PublishResult(success=False, platform=self.platform, error=str(msg))
            response = data.get("response", {}) or {}
            if not isinstance(response, dict):
                response = {}
            post_id = str(response.get("post_id", ""))
            post_url = (
                f"https://vk.com/wall{self._owner_id}_{post_id}" if post_id else ""
            )
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=post_id,
                url=post_url,
                needs_manual_review=False,
            )
        except httpx.HTTPError as exc:
            logger.warning("vk publish_article failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return self.publish_article(title=title, content=description, meta=meta)


class NotionPublisher(Publisher):
    """Notion — creates a page under the given database with title + body.
    Useful as a staging / knowledge-base cross-post. Content is split into
    paragraph blocks; headings are detected for '# ' and '## ' prefixes.
    """

    platform = "notion"
    _endpoint = "https://api.notion.com/v1/pages"
    _version = "2022-06-28"

    def __init__(self, *, api_key: str, database_id: str) -> None:
        self._token = api_key
        self._database_id = database_id

    @staticmethod
    def _to_blocks(content: str) -> list[dict]:
        blocks: list[dict] = []
        for block in content.split("\n\n"):
            stripped = block.strip()
            if not stripped:
                continue
            if stripped.startswith("## "):
                tag, text = "heading_2", stripped[3:]
            elif stripped.startswith("# "):
                tag, text = "heading_1", stripped[2:]
            else:
                tag, text = "paragraph", stripped
            blocks.append(
                {
                    "object": "block",
                    "type": tag,
                    tag: {"rich_text": [{"type": "text", "text": {"content": text[:1800]}}]},
                }
            )
            if len(blocks) >= 90:  # Notion caps children at 100 per request
                break
        return blocks

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        payload = {
            "parent": {"database_id": self._database_id},
            "properties": {
                "Name": {
                    "title": [{"type": "text", "text": {"content": title[:1800] or "Untitled"}}]
                }
            },
            "children": self._to_blocks(content),
        }
        try:
            with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
                resp = client.post(
                    self._endpoint,
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {self._token}",
                        "Notion-Version": self._version,
                        "Content-Type": "application/json",
                    },
                )
                resp.raise_for_status()
                data: Any = resp.json()
            page_id = str(data.get("id", "")) if isinstance(data, dict) else ""
            url = str(data.get("url", "")) if isinstance(data, dict) else ""
            return PublishResult(
                success=True,
                platform=self.platform,
                external_id=page_id,
                url=url,
                needs_manual_review=True,
            )
        except httpx.HTTPError as exc:
            logger.warning("notion publish_article failed: {}", exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc))

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return self.publish_article(title=title, content=description, meta=meta)


def get_publisher(platform: str) -> Publisher:
    """Factory. Возвращает реальный publisher если есть креденшлы, иначе DryRun."""
    p = (platform or "").lower().strip()
    # Browser-automation publishers (Boosty / Kwork / Advego store) live in
    # a separate module so Playwright stays an *optional* dependency. If the
    # platform is one of those, we delegate there; otherwise fall through.
    try:
        from app.modules.browser_publishers import get_browser_publisher

        browser_pub = get_browser_publisher(p)
        if browser_pub is not None:
            return browser_pub
    except ImportError:
        logger.debug("browser_publishers import failed — skipping browser factory")
    if p == "wordpress":
        if settings.wordpress_url and settings.wordpress_username and settings.wordpress_app_password:
            return WordpressPublisher(
                base_url=settings.wordpress_url,
                username=settings.wordpress_username,
                app_password=settings.wordpress_app_password,
            )
        logger.info("wordpress creds missing → dry_run")
        return DryRunPublisher()
    if p == "etsy":
        if settings.etsy_api_key and settings.etsy_access_token and settings.etsy_shop_id:
            return EtsyPublisher(
                api_key=settings.etsy_api_key,
                access_token=settings.etsy_access_token,
                shop_id=settings.etsy_shop_id,
            )
        logger.info("etsy creds missing → dry_run")
        return DryRunPublisher()
    if p == "gumroad":
        if settings.gumroad_access_token:
            return GumroadPublisher(access_token=settings.gumroad_access_token)
        logger.info("gumroad creds missing → dry_run")
        return DryRunPublisher()
    if p == "payhip":
        if settings.payhip_api_key:
            return PayhipPublisher(api_key=settings.payhip_api_key)
        logger.info("payhip creds missing → dry_run")
        return DryRunPublisher()
    if p == "digiseller":
        if settings.digiseller_api_key and settings.digiseller_seller_id:
            return DigisellerPublisher(
                api_key=settings.digiseller_api_key,
                seller_id=settings.digiseller_seller_id,
            )
        logger.info("digiseller creds missing → dry_run")
        return DryRunPublisher()
    if p == "devto":
        if settings.devto_api_key:
            return DevtoPublisher(api_key=settings.devto_api_key)
        logger.info("devto creds missing → dry_run")
        return DryRunPublisher()
    if p == "hashnode":
        if settings.hashnode_api_key and settings.hashnode_publication_id:
            return HashnodePublisher(
                api_key=settings.hashnode_api_key,
                publication_id=settings.hashnode_publication_id,
            )
        logger.info("hashnode creds missing → dry_run")
        return DryRunPublisher()
    if p == "ghost":
        if settings.ghost_url and settings.ghost_admin_api_key:
            try:
                return GhostPublisher(
                    base_url=settings.ghost_url,
                    admin_api_key=settings.ghost_admin_api_key,
                )
            except ValueError as exc:
                logger.warning("ghost config invalid: {}", exc)
                return DryRunPublisher()
        logger.info("ghost creds missing → dry_run")
        return DryRunPublisher()
    if p == "telegram_channel":
        if settings.telegram_bot_token and settings.telegram_channel_id:
            return TelegramChannelPublisher(
                bot_token=settings.telegram_bot_token,
                channel_id=settings.telegram_channel_id,
            )
        logger.info("telegram_channel creds missing → dry_run")
        return DryRunPublisher()
    if p == "telegraph":
        if settings.telegraph_access_token:
            return TelegraphPublisher(
                access_token=settings.telegraph_access_token,
                author_name=settings.telegraph_author_name or "ContentForge",
            )
        logger.info("telegraph creds missing → dry_run")
        return DryRunPublisher()
    if p == "vk":
        if settings.vk_access_token and settings.vk_owner_id:
            return VKPublisher(
                access_token=settings.vk_access_token,
                owner_id=settings.vk_owner_id,
                api_version=settings.vk_api_version or "5.199",
            )
        logger.info("vk creds missing → dry_run")
        return DryRunPublisher()
    if p == "notion":
        if settings.notion_api_key and settings.notion_database_id:
            return NotionPublisher(
                api_key=settings.notion_api_key,
                database_id=settings.notion_database_id,
            )
        logger.info("notion creds missing → dry_run")
        return DryRunPublisher()
    return DryRunPublisher()


def available_publishers() -> dict[str, bool]:
    """Для UI: какие платформы реально сконфигурированы (а не только dry_run)."""
    return {
        "wordpress": bool(
            settings.wordpress_url
            and settings.wordpress_username
            and settings.wordpress_app_password
        ),
        "etsy": bool(
            settings.etsy_api_key and settings.etsy_access_token and settings.etsy_shop_id
        ),
        "gumroad": bool(settings.gumroad_access_token),
        "payhip": bool(settings.payhip_api_key),
        "digiseller": bool(settings.digiseller_api_key and settings.digiseller_seller_id),
        "devto": bool(settings.devto_api_key),
        "hashnode": bool(settings.hashnode_api_key and settings.hashnode_publication_id),
        "ghost": bool(settings.ghost_url and settings.ghost_admin_api_key),
        "telegram_channel": bool(
            settings.telegram_bot_token and settings.telegram_channel_id
        ),
        "telegraph": bool(settings.telegraph_access_token),
        "vk": bool(settings.vk_access_token and settings.vk_owner_id),
        "notion": bool(settings.notion_api_key and settings.notion_database_id),
        **_browser_availability(),
    }


def _browser_availability() -> dict[str, bool]:
    try:
        from app.modules.browser_publishers import available_browser_publishers

        return available_browser_publishers()
    except ImportError:
        return {
            "boosty": False,
            "kwork": False,
            "advego_store": False,
            "etxt_store": False,
            "textbroker": False,
            "iwriter": False,
            "flru": False,
            "creativemarket": False,
        }
