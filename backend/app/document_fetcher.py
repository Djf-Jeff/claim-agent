from __future__ import annotations

import re
from dataclasses import dataclass
from html import unescape
from urllib.parse import urlparse

import httpx

from .evidence_store import SourceItem, tokenize
from .models import Claim


MAX_HTML_CHARS = 250_000
MIN_PASSAGE_CHARS = 80


@dataclass(frozen=True)
class EvidencePassage:
    title: str
    source: str
    url: str
    published_at: str
    snippet: str
    keywords: tuple[str, ...]
    authority: int
    score: int


def fetch_best_passages(claim: Claim, item: SourceItem, limit: int = 2) -> list[SourceItem]:
    if not should_fetch(item.url):
        return []
    html = fetch_html(item.url)
    if not html:
        return []
    text = html_to_text(html)
    passages = rank_passages(claim, text, item, limit=limit)
    return [
        SourceItem(
            title=passage.title,
            source=passage.source,
            url=passage.url,
            published_at=passage.published_at,
            snippet=passage.snippet,
            keywords=passage.keywords,
            authority=passage.authority,
        )
        for passage in passages
    ]


def fetch_url_text(url: str, max_chars: int = 12_000) -> str:
    if not should_fetch(url):
        return ""
    html = fetch_html(url, timeout_seconds=8.0)
    if not html:
        return ""
    title = extract_title(html)
    text = html_to_text(html)
    if not text:
        return ""
    if title and title not in text[:500]:
        return f"{title}\n\n{text[:max_chars]}"
    return text[:max_chars]


def should_fetch(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    lowered_path = parsed.path.lower()
    if lowered_path.endswith((".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx")):
        return False
    return True


def fetch_html(url: str, timeout_seconds: float = 4.0) -> str:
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
            response = client.get(url)
            content_type = response.headers.get("content-type", "").lower()
            if response.status_code >= 400 or "html" not in content_type:
                return ""
            return response.text[:MAX_HTML_CHARS]
    except Exception:
        return ""


def html_to_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|noscript|svg|canvas).*?</\1>", " ", html)
    html = re.sub(r"(?is)<br\s*/?>", "\n", html)
    html = re.sub(r"(?is)</(p|div|section|article|li|h1|h2|h3|tr)>", "\n", html)
    text = re.sub(r"(?is)<[^>]+>", " ", html)
    text = unescape(text)
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    useful = [line for line in lines if len(line) >= 40]
    return "\n".join(useful)


def extract_title(html: str) -> str:
    match = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
    if not match:
        return ""
    return re.sub(r"\s+", " ", unescape(match.group(1))).strip()


def rank_passages(claim: Claim, text: str, item: SourceItem, limit: int) -> list[EvidencePassage]:
    claim_tokens = tokenize(claim.text)
    passages = split_passages(text)
    scored: list[EvidencePassage] = []
    for passage in passages:
        passage_tokens = tokenize(passage)
        shared = claim_tokens.intersection(passage_tokens)
        if len(shared) < 2:
            continue
        score = len(shared) * 3 + sum(1 for token in shared if len(token) >= 5)
        scored.append(
            EvidencePassage(
                title=item.title,
                source=f"{item.source} / page",
                url=item.url,
                published_at=item.published_at,
                snippet=passage[:520],
                keywords=tuple(sorted(passage_tokens))[:24],
                authority=item.authority,
                score=score,
            )
        )
    scored.sort(key=lambda passage: passage.score, reverse=True)
    return scored[:limit]


def split_passages(text: str) -> list[str]:
    raw_parts = re.split(r"\n+|(?<=[.!?。！？])\s+", text)
    passages: list[str] = []
    buffer = ""
    for part in raw_parts:
        part = part.strip()
        if not part:
            continue
        if len(buffer) < MIN_PASSAGE_CHARS:
            buffer = f"{buffer} {part}".strip()
        else:
            passages.append(buffer)
            buffer = part
    if buffer:
        passages.append(buffer)
    return [passage for passage in passages if len(passage) >= MIN_PASSAGE_CHARS]
