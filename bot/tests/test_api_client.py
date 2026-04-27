from __future__ import annotations

import httpx
import pytest

from bot.api_client import BackendClient


@pytest.mark.asyncio
async def test_list_articles_uses_admin_token() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        return httpx.Response(
            200,
            json=[{"id": 1, "title": "x", "status": "draft", "quality_score": 75}],
        )

    transport = httpx.MockTransport(handler)
    client = BackendClient(base_url="http://test", admin_token="secret123")

    async def _patched_get(self, path: str, **params):  # type: ignore[no-untyped-def]
        async with httpx.AsyncClient(
            base_url=self.base_url, transport=transport
        ) as c:
            r = await c.get(path, params=params or None, headers=self._headers())
            r.raise_for_status()
            return r.json()

    BackendClient._get = _patched_get  # type: ignore[method-assign]
    try:
        items = await client.list_articles(limit=10)
    finally:
        # Clean up the monkey-patch so other tests in the run see the real method.
        del BackendClient._get  # type: ignore[attr-defined]
    assert items[0]["title"] == "x"
    assert captured["auth"] == "Bearer secret123"
    assert "limit=10" in captured["url"]


def test_client_skips_auth_header_when_no_token() -> None:
    client = BackendClient(base_url="http://test", admin_token="")
    assert client._headers() == {}


def test_client_sends_bearer_when_token_set() -> None:
    client = BackendClient(base_url="http://test", admin_token="abc")
    assert client._headers() == {"Authorization": "Bearer abc"}
