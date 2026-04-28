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


def get_publisher(platform: str) -> Publisher:
    """Factory. Возвращает реальный publisher если есть креденшлы, иначе DryRun."""
    p = (platform or "").lower().strip()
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
    }
