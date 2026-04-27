from __future__ import annotations

import json

import pytest

from app.modules.news_adapters import google_news_rss, reddit
from app.modules.news_adapters._common import parse_rfc2822, parse_rss, strip_html

GOOGLE_RSS = """<?xml version='1.0' encoding='UTF-8'?>
<rss version='2.0'>
<channel>
  <title>Google News</title>
  <item>
    <title>Bitcoin halving 2028 — analysts call it 'the quietest yet'</title>
    <link>https://example.com/btc-halving</link>
    <pubDate>Sun, 27 Apr 2026 12:00:00 GMT</pubDate>
    <description>&lt;a&gt;Bitcoin&lt;/a&gt; halving expected.</description>
    <source url='https://example.com'>Example News</source>
  </item>
  <item>
    <title>Other story</title>
    <link>https://example.com/other</link>
    <pubDate>Sat, 26 Apr 2026 12:00:00 GMT</pubDate>
    <description>desc</description>
  </item>
</channel></rss>
"""


def test_parse_rfc2822_handles_none() -> None:
    assert parse_rfc2822(None) is None
    assert parse_rfc2822("") is None
    assert parse_rfc2822("not a date") is None


def test_parse_rfc2822_returns_aware_datetime() -> None:
    dt = parse_rfc2822("Sun, 27 Apr 2026 12:00:00 GMT")
    assert dt is not None
    assert dt.tzinfo is not None


def test_strip_html_removes_tags() -> None:
    assert strip_html("<a href='x'>hello</a> world") == "hello world"


def test_parse_rss_extracts_items() -> None:
    items = parse_rss(GOOGLE_RSS)
    assert len(items) == 2
    assert items[0]["url"] == "https://example.com/btc-halving"
    assert "halving" in items[0]["title"]


def test_google_news_adapter_uses_http_get(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(google_news_rss, "http_get", lambda url, **_: GOOGLE_RSS)
    adapter = google_news_rss.GoogleNewsRssAdapter()
    items = adapter.fetch("crypto", ["bitcoin halving"])
    assert len(items) == 2
    assert items[0].title.startswith("Bitcoin halving")
    assert items[0].url == "https://example.com/btc-halving"
    assert items[0].relevance_score == 5
    assert items[0].published_at is not None


def test_google_news_adapter_no_keywords_uses_slug(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    def fake(url, **kw):
        captured["url"] = url
        return GOOGLE_RSS

    monkeypatch.setattr(google_news_rss, "http_get", fake)
    google_news_rss.GoogleNewsRssAdapter().fetch("crypto", [])
    assert "crypto" in captured["url"]


def test_reddit_adapter_skips_nsfw(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "data": {
            "children": [
                {
                    "data": {
                        "title": "Adult only",
                        "permalink": "/r/x/comments/1",
                        "score": 10,
                        "over_18": True,
                        "created_utc": 1714214400,
                    }
                },
                {
                    "data": {
                        "title": "Useful post",
                        "permalink": "/r/CryptoCurrency/comments/2",
                        "score": 1500,
                        "over_18": False,
                        "created_utc": 1714214400,
                        "selftext": "Body here",
                    }
                },
            ]
        }
    }
    monkeypatch.setattr(reddit, "http_get", lambda url, **_: json.dumps(payload))
    monkeypatch.setattr(reddit.RedditAdapter, "_subs_for", staticmethod(lambda slug: ["CryptoCurrency"]))
    items = reddit.RedditAdapter().fetch("crypto", [])
    titles = [it.title for it in items]
    assert "Adult only" not in titles
    assert any("Useful post" in t for t in titles)
