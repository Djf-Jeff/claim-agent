from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import httpx

from .evidence_store import SourceItem, tokenize
from .qwen_client import get_config


BRAVE_WEB_SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"


def search_brave(query: str, limit: int = 5, timeout_seconds: float = 5.0) -> list[SourceItem]:
    api_key = get_config("BRAVE_SEARCH_API_KEY")
    if not api_key:
        return []
    try:
        with httpx.Client(timeout=timeout_seconds, follow_redirects=True) as client:
            response = client.get(
                BRAVE_WEB_SEARCH_URL,
                params={
                    "q": query,
                    "count": min(max(limit, 1), 10),
                    "search_lang": "en",
                    "country": "us",
                    "safesearch": "moderate",
                    "text_decorations": False,
                    "spellcheck": True,
                },
                headers={
                    "Accept": "application/json",
                    "Accept-Encoding": "gzip",
                    "X-Subscription-Token": api_key,
                },
            )
            if response.status_code >= 400:
                return []
            return parse_brave_results(response.json(), query, limit)
    except Exception:
        return []


def parse_brave_results(payload: dict[str, Any], query: str, limit: int) -> list[SourceItem]:
    rows = payload.get("web", {}).get("results", [])
    items: list[SourceItem] = []
    for row in rows[:limit]:
        title = clean(row.get("title"))
        url = clean(row.get("url"))
        snippet = clean(row.get("description") or row.get("extra_snippets", [""])[0])
        if not title or not url:
            continue
        items.append(
            SourceItem(
                title=title,
                source=f"Brave Search / {source_name(url)}",
                url=url,
                published_at=published_at(row),
                snippet=snippet[:520] or f"Brave Search result for: {query}",
                keywords=tuple(sorted(tokenize(f"{title} {snippet}")))[:24],
                authority=authority_for_url(url),
            )
        )
    return items


def published_at(row: dict[str, Any]) -> str:
    age = clean(row.get("age"))
    if age:
        return age
    return "live"


def clean(value: object) -> str:
    if isinstance(value, list):
        value = " ".join(str(item) for item in value)
    return " ".join(str(value or "").split())


def source_name(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def authority_for_url(url: str) -> int:
    host = urlparse(url).netloc.lower()
    if any(host.endswith(domain) for domain in (".gov", ".edu")):
        return 5
    if any(domain in host for domain in ("nih.gov", "ncbi.nlm.nih.gov", "who.int", "stanford.edu", "mit.edu")):
        return 5
    if any(domain in host for domain in ("nature.com", "science.org", "acm.org", "ieee.org", "springer.com", "arxiv.org")):
        return 5
    if any(domain in host for domain in ("reuters.com", "apnews.com", "bbc.com", "nytimes.com", "wikipedia.org")):
        return 4
    return 3
