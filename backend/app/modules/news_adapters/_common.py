from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx
from loguru import logger


def http_get(url: str, *, timeout: float = 10.0, headers: dict | None = None) -> str:
    default_headers = {
        "User-Agent": "ContentForgeAI/0.1 (+https://github.com/rpauts2/contentforge-ai)",
        "Accept": "*/*",
    }
    if headers:
        default_headers.update(headers)
    with httpx.Client(timeout=timeout, follow_redirects=True, headers=default_headers) as client:
        response = client.get(url)
        response.raise_for_status()
        return response.text


def parse_rfc2822(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


def parse_rss(xml_text: str) -> list[dict]:
    """Returns list of ``{title,url,description,pub_date,source}`` dicts."""
    items: list[dict] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        logger.warning("rss parse error: {}", exc)
        return items
    for item_el in root.iter("item"):
        items.append(
            {
                "title": _text(item_el, "title"),
                "url": _text(item_el, "link"),
                "description": _text(item_el, "description"),
                "pub_date": _text(item_el, "pubDate"),
                "source": _text(item_el, "source"),
            }
        )
    return items


def _text(el: ET.Element, tag: str) -> str:
    found = el.find(tag)
    if found is None or found.text is None:
        return ""
    return found.text.strip()


_TAG_RE = re.compile(r"<[^>]+>")


def strip_html(value: str) -> str:
    return _TAG_RE.sub("", value).strip()
