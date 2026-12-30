"""News collection and lightweight event tagging for Shubh Stocks.

Uses Google News RSS search feeds as a discovery layer. Headlines always retain
their publisher, timestamp and original article URL. This module does not make
price forecasts or trade recommendations.
"""
from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
import re
import time
from typing import Any
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

_FEED_URL = "https://news.google.com/rss/search"
_HEADERS = {"User-Agent": "ShubhStocks/1.0 (educational market research)"}
_TIMEOUT_SECONDS = 8
_MAX_FEED_BYTES = 1_500_000

_MARKET_QUERIES = {
    "India": [
        '"Indian stock market" OR NSE OR BSE',
        'India economy RBI inflation interest rates markets',
    ],
    "US": [
        '"US stock market" OR Nasdaq OR NYSE',
        'Federal Reserve US inflation jobs economy markets',
    ],
}

_POSITIVE = {
    "beat", "beats", "growth", "grows", "upgrade", "upgraded", "profit",
    "profits", "record", "surge", "surges", "strong", "partnership",
    "approval", "approved", "expansion", "dividend", "buyback",
}
_NEGATIVE = {
    "miss", "misses", "decline", "declines", "downgrade", "downgraded",
    "loss", "losses", "probe", "investigation", "penalty", "fine",
    "fraud", "default", "cuts", "cut", "fall", "falls", "weak",
    "resignation", "recall", "lawsuit", "ban", "breach",
}
_EVENT_TERMS = {
    "earnings": ("earnings", "quarterly results", "results", "revenue", "profit"),
    "regulation": ("sebi", "sec ", "regulator", "regulation", "compliance", "penalty"),
    "central bank": ("rbi", "federal reserve", "fed rate", "interest rate", "monetary policy"),
    "corporate action": ("dividend", "buyback", "stock split", "bonus issue"),
    "merger / acquisition": ("merger", "acquisition", "acquires", "takeover"),
    "macro / economy": ("inflation", "gdp", "unemployment", "jobs data", "budget"),
    "legal / governance": ("investigation", "lawsuit", "fraud", "resignation", "probe"),
}


def _market_name(market: str) -> str:
    return "India" if str(market).lower().startswith("india") else "US"


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def _safe_article_url(value: str) -> str:
    """Accept only ordinary web links from the RSS feed; reject executable or malformed URLs."""
    candidate = str(value or "").strip()
    if not candidate or len(candidate) > 2048:
        return ""
    try:
        parsed = urlsplit(candidate)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return ""
        # Reject embedded credentials and malformed port declarations.
        if parsed.username is not None or parsed.password is not None:
            return ""
        _ = parsed.port
    except ValueError:
        return ""
    return candidate


def _parse_date(value: str) -> str:
    if not value:
        return ""
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat(timespec="minutes")
    except (TypeError, ValueError, OverflowError):
        return ""


def classify_headline(title: str) -> dict[str, Any]:
    """Return transparent keyword tags, not a trained sentiment model."""
    text = (title or "").lower()
    words = set(re.findall(r"[a-z]+", text))
    positive_hits = sorted(words.intersection(_POSITIVE))
    negative_hits = sorted(words.intersection(_NEGATIVE))
    score = len(positive_hits) - len(negative_hits)
    if score > 0:
        sentiment = "Positive"
    elif score < 0:
        sentiment = "Negative"
    else:
        sentiment = "Neutral / unclear"

    event = "General market"
    for label, terms in _EVENT_TERMS.items():
        if any(term in text for term in terms):
            event = label
            break

    return {
        "sentiment": sentiment,
        "event": event,
        "positive_terms": positive_hits,
        "negative_terms": negative_hits,
        "method": "Keyword-assisted; verify the article context",
    }


def _fetch_feed(query: str, market: str, max_items: int = 15) -> list[dict[str, Any]]:
    region = "IN" if market == "India" else "US"
    language = "en-IN" if market == "India" else "en-US"
    params = urlencode({"q": query, "hl": language, "gl": region, "ceid": f"{region}:en"})
    request = Request(f"{_FEED_URL}?{params}", headers=_HEADERS)
    with urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
        payload = response.read(_MAX_FEED_BYTES + 1)
    if len(payload) > _MAX_FEED_BYTES:
        payload = payload[:_MAX_FEED_BYTES]

    root = ET.fromstring(payload)
    items = []
    for node in root.findall("./channel/item")[:max_items]:
        title = _clean_text(node.findtext("title", ""))
        link = _safe_article_url(node.findtext("link", ""))
        source_node = node.find("source")
        source = _clean_text(source_node.text if source_node is not None else "")
        published = _parse_date(node.findtext("pubDate", ""))
        if not title or not link:
            continue
        items.append({
            "title": title,
            "url": link,
            "source": source or "Publisher not identified",
            "published_utc": published,
            "query": query,
        })
    return items


def fetch_market_news(market: str = "India", company: str = "", limit: int = 30) -> dict[str, Any]:
    """Fetch market headlines with per-query failure isolation and deduplication."""
    market = _market_name(market)
    queries = list(_MARKET_QUERIES[market])
    company = str(company or "").strip()
    if company:
        queries.insert(0, f'"{company}" stock OR shares OR company')

    collected: list[dict[str, Any]] = []
    errors: list[str] = []
    for query in queries:
        try:
            collected.extend(_fetch_feed(query, market))
        except Exception as exc:
            errors.append(f"{query}: {type(exc).__name__}")
        time.sleep(0.05)

    unique: dict[str, dict[str, Any]] = {}
    for item in collected:
        key = re.sub(r"[^a-z0-9]+", "", item["title"].lower())
        if key and key not in unique:
            item.update(classify_headline(item["title"]))
            unique[key] = item

    articles = list(unique.values())
    articles.sort(key=lambda row: row.get("published_utc") or "", reverse=True)
    return {
        "market": market,
        "company_query": company,
        "articles": articles[:max(1, min(int(limit), 60))],
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "feed_count": len(queries),
        "successful_feeds": len(queries) - len(errors),
        "errors": errors,
        "source_note": "Google News RSS search results. Open the publisher article to verify details.",
    }
