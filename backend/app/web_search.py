from __future__ import annotations

import re
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import httpx

from .evidence_store import SourceItem, tokenize


DUCKDUCKGO_HTML_URL = "https://html.duckduckgo.com/html/"


def search_web(query: str, limit: int = 5, timeout_seconds: float = 6.0) -> list[SourceItem]:
    """Keyless general web search fallback.

    This is intentionally isolated from the rest of the retrieval stack so it can
    be replaced by Brave/Bing/Tavily once an API key is available.
    """
    try:
        with httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0 Safari/537.36"
                )
            },
        ) as client:
            response = client.post(DUCKDUCKGO_HTML_URL, data={"q": query})
            if response.status_code >= 400:
                return []
            return parse_duckduckgo_html(response.text, query, limit)
    except Exception:
        return []


def parse_duckduckgo_html(html: str, query: str, limit: int) -> list[SourceItem]:
    results: list[SourceItem] = []
    blocks = re.findall(r'<div class="result results_links.*?</div>\s*</div>', html, flags=re.S)
    if not blocks:
        blocks = re.findall(r'<a rel="nofollow" class="result__a".*?</a>.*?(?:<a class="result__snippet".*?</a>|<div class="result__snippet".*?</div>)', html, flags=re.S)

    for block in blocks:
        title_match = re.search(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, flags=re.S)
        snippet_match = re.search(r'class="result__snippet"[^>]*>(.*?)</(?:a|div)>', block, flags=re.S)
        if not title_match:
            continue
        raw_url, raw_title = title_match.groups()
        url = normalize_duckduckgo_url(raw_url)
        title = clean_html(raw_title)
        snippet = clean_html(snippet_match.group(1)) if snippet_match else ""
        if not url or not title:
            continue
        results.append(
            SourceItem(
                title=title,
                source=f"Web Search / {source_name(url)}",
                url=url,
                published_at="live",
                snippet=snippet[:420] or f"General web search result for: {query}",
                keywords=tuple(sorted(tokenize(f"{title} {snippet}")))[:24],
                authority=authority_for_url(url),
            )
        )
        if len(results) >= limit:
            break
    return results


def normalize_duckduckgo_url(raw_url: str) -> str:
    url = unescape(raw_url)
    parsed = urlparse(url)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        if target:
            return unquote(target)
    if url.startswith("//"):
        return f"https:{url}"
    return url


def authority_for_url(url: str) -> int:
    host = urlparse(url).netloc.lower()
    if any(host.endswith(domain) for domain in (".gov", ".edu")):
        return 5
    if any(domain in host for domain in ("wikipedia.org", "who.int", "nih.gov", "ncbi.nlm.nih.gov")):
        return 5
    if any(domain in host for domain in ("nature.com", "science.org", "acm.org", "ieee.org", "springer.com")):
        return 5
    if any(domain in host for domain in ("reuters.com", "apnews.com", "bbc.com", "nytimes.com")):
        return 4
    return 3


def source_name(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def clean_html(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", value)
    value = unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def unescape(value: str) -> str:
    replacements = {
        "&amp;": "&",
        "&quot;": '"',
        "&#x27;": "'",
        "&#39;": "'",
        "&lt;": "<",
        "&gt;": ">",
    }
    for key, replacement in replacements.items():
        value = value.replace(key, replacement)
    return value
