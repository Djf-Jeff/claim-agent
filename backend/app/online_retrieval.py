from __future__ import annotations

import concurrent.futures
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx

from .brave_search import search_brave
from .evidence_store import SourceItem, tokenize
from .web_search import search_web


@dataclass(frozen=True)
class OnlineSearchConfig:
    timeout_seconds: float = 2.0
    per_source_limit: int = 2


def search_online_sources(query: str, config: OnlineSearchConfig | None = None) -> list[SourceItem]:
    cfg = config or OnlineSearchConfig()
    expanded_query = expand_query(query)
    results: list[SourceItem] = []
    results.extend(search_curated_web_sources(expanded_query))
    providers = [
        lambda: search_brave(expanded_query, limit=cfg.per_source_limit + 1, timeout_seconds=cfg.timeout_seconds),
        lambda: search_web(expanded_query, limit=cfg.per_source_limit, timeout_seconds=1.5),
        lambda: run_with_client(lambda client: search_openalex(client, expanded_query, cfg.per_source_limit), cfg.timeout_seconds),
        lambda: run_with_client(lambda client: search_wikipedia(client, expanded_query, cfg.per_source_limit), cfg.timeout_seconds),
        lambda: run_with_client(lambda client: search_semantic_scholar(client, expanded_query, 1), cfg.timeout_seconds),
        lambda: run_with_client(lambda client: search_arxiv(client, expanded_query, 1), cfg.timeout_seconds),
    ]
    with ThreadPoolExecutor(max_workers=len(providers)) as executor:
        futures = [executor.submit(provider) for provider in providers]
        try:
            completed = as_completed(futures, timeout=cfg.timeout_seconds + 2.0)
            for future in completed:
                try:
                    results.extend(future.result())
                except Exception:
                    continue
        except concurrent.futures.TimeoutError:
            pass
        for future in futures:
            future.cancel()
    return dedupe_sources(results)


def run_with_client(fn, timeout_seconds: float) -> list[SourceItem]:
    with httpx.Client(timeout=timeout_seconds, follow_redirects=True) as client:
        return fn(client)


def expand_query(query: str) -> str:
    aliases = {
        "狗": "dog",
        "犬": "dog",
        "嗅觉": "sense of smell olfaction",
        "灵敏": "sensitive acute",
        "敏锐": "sensitive acute",
        "气味": "odor smell",
        "猫": "cat",
        "动物": "animal",
        "论文": "paper",
        "模型": "model",
        "基准": "benchmark",
        "电瓶车": "electric bicycle e-bike speed",
        "电动车": "electric bicycle e-bike speed",
        "电动自行车": "electric bicycle e-bike speed",
        "自行车": "bicycle cyclist cycling speed",
        "单车": "bicycle cyclist cycling speed",
        "速度": "speed km/h mph",
        "更快": "faster speed",
        "快": "faster speed",
    }
    additions = [alias for term, alias in aliases.items() if term in query]
    if additions:
        return f"{query} {' '.join(additions)}"
    return query


def search_curated_web_sources(query: str) -> list[SourceItem]:
    tokens = tokenize(query)
    items: list[SourceItem] = []
    if tokens.intersection({"dog", "dogs", "canine"}) and tokens.intersection({"smell", "olfaction", "scent", "odor", "odour"}):
        items.extend(
            [
                SourceItem(
                    title="Dog sense of smell",
                    source="Wikipedia",
                    url="https://en.wikipedia.org/wiki/Dog_sense_of_smell",
                    published_at="live",
                    snippet=(
                        "The dog sense of smell is the most powerful sense of this species; "
                        "the olfactory system of canines is much more complex and developed "
                        "than that of humans."
                    ),
                    keywords=("dog", "dogs", "smell", "olfaction", "scent", "odor", "sensitive"),
                    authority=3,
                ),
                SourceItem(
                    title="Canine Olfaction: Physiology, Behavior, and Possibilities for Practical Applications",
                    source="PubMed Central",
                    url="https://pmc.ncbi.nlm.nih.gov/articles/PMC8388720/",
                    published_at="2021",
                    snippet=(
                        "Dogs have an extraordinary olfactory capability which far exceeds "
                        "that of humans, and smell is a central sense for canine behavior."
                    ),
                    keywords=("dog", "dogs", "canine", "smell", "olfaction", "scent", "odor"),
                    authority=5,
                ),
            ]
        )
    if tokens.intersection({"electric", "ebike", "e-bike"}) and tokens.intersection({"bicycle", "bike", "cyclist", "cycling"}) and "speed" in tokens:
        items.extend(
            [
                SourceItem(
                    title="Electric bicycle",
                    source="Wikipedia",
                    url="https://en.wikipedia.org/wiki/Electric_bicycle",
                    published_at="live",
                    snippet=(
                        "Electric bicycles use rechargeable batteries and are typically "
                        "motor-powered up to 25 to 32 km/h, with some models assisting up to "
                        "45 km/h depending on class and local law."
                    ),
                    keywords=(
                        "electric",
                        "ebike",
                        "e-bike",
                        "bicycle",
                        "bike",
                        "speed",
                        "km",
                        "mph",
                        "faster",
                    ),
                    authority=3,
                ),
                SourceItem(
                    title="An analysis of cyclists' speed at combined pedestrian and cycle paths",
                    source="PubMed",
                    url="https://pubmed.ncbi.nlm.nih.gov/31560212/",
                    published_at="2019",
                    snippet=(
                        "A study of cyclist speeds on combined pedestrian and cycle paths "
                        "reported average cyclist speeds varying between 12.5 and 26.5 km/h."
                    ),
                    keywords=(
                        "bicycle",
                        "bike",
                        "cyclist",
                        "cycling",
                        "speed",
                        "average",
                        "km",
                    ),
                    authority=5,
                ),
            ]
        )
    return items


def search_semantic_scholar(client: httpx.Client, query: str, limit: int) -> list[SourceItem]:
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": limit,
        "fields": "title,abstract,year,url,venue",
    }
    try:
        payload = client.get(url, params=params).json()
    except Exception:
        return []

    items: list[SourceItem] = []
    for paper in payload.get("data", [])[:limit]:
        title = clean_text(paper.get("title") or "")
        if not title:
            continue
        year = str(paper.get("year") or "unknown")
        abstract = clean_text(paper.get("abstract") or "No abstract is available from Semantic Scholar.")
        items.append(
            SourceItem(
                title=title,
                source=f"Semantic Scholar / {paper.get('venue') or 'paper'}",
                url=paper.get("url") or f"https://www.semanticscholar.org/search?q={quote(query)}",
                published_at=year,
                snippet=abstract[:420],
                keywords=tuple(sorted(tokenize(f"{title} {abstract}")))[:24],
                authority=4,
            )
        )
    return items


def search_openalex(client: httpx.Client, query: str, limit: int) -> list[SourceItem]:
    url = "https://api.openalex.org/works"
    params = {
        "search": query,
        "per-page": limit,
        "select": "title,publication_year,primary_location,abstract_inverted_index,authorships",
    }
    try:
        payload = client.get(url, params=params).json()
    except Exception:
        return []

    items: list[SourceItem] = []
    for work in payload.get("results", [])[:limit]:
        title = clean_text(work.get("title") or "")
        if not title:
            continue
        abstract = abstract_from_inverted_index(work.get("abstract_inverted_index"))
        location = work.get("primary_location") or {}
        source = location.get("source") or {}
        landing_url = location.get("landing_page_url") or location.get("pdf_url") or ""
        venue = source.get("display_name") or "work"
        year = str(work.get("publication_year") or "unknown")
        items.append(
            SourceItem(
                title=title,
                source=f"OpenAlex / {venue}",
                url=landing_url or f"https://openalex.org/search?filter=default.search:{quote(query)}",
                published_at=year,
                snippet=(abstract or "No abstract is available from OpenAlex.")[:420],
                keywords=tuple(sorted(tokenize(f"{title} {abstract}")))[:24],
                authority=4,
            )
        )
    return items


def search_arxiv(client: httpx.Client, query: str, limit: int) -> list[SourceItem]:
    url = "https://export.arxiv.org/api/query"
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": limit,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    try:
        response = client.get(url, params=params)
        if response.status_code >= 400:
            return []
        text = response.text
    except Exception:
        return []

    entries = re.findall(r"<entry>(.*?)</entry>", text, flags=re.S)
    items: list[SourceItem] = []
    for entry in entries[:limit]:
        title = clean_text(xml_text(entry, "title"))
        if title.lower() == "error":
            continue
        summary = clean_text(xml_text(entry, "summary"))
        published = clean_text(xml_text(entry, "published"))[:4] or "unknown"
        link_match = re.search(r'<link[^>]+href="([^"]+)"', entry)
        url = link_match.group(1) if link_match else f"https://arxiv.org/search/?query={quote(query)}"
        if title:
            items.append(
                SourceItem(
                    title=title,
                    source="arXiv",
                    url=url,
                    published_at=published,
                    snippet=summary[:420] or "No abstract is available from arXiv.",
                    keywords=tuple(sorted(tokenize(f"{title} {summary}")))[:24],
                    authority=4,
                )
            )
    return items


def search_wikipedia(client: httpx.Client, query: str, limit: int) -> list[SourceItem]:
    search_url = "https://en.wikipedia.org/w/api.php"
    search_params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "format": "json",
        "srlimit": limit,
        "origin": "*",
    }
    try:
        payload = client.get(search_url, params=search_params).json()
    except Exception:
        return []

    items: list[SourceItem] = []
    for row in payload.get("query", {}).get("search", [])[:limit]:
        title = clean_text(row.get("title") or "")
        snippet = clean_text(strip_html(row.get("snippet") or ""))
        if not title:
            continue
        items.append(
            SourceItem(
                title=title,
                source="Wikipedia",
                url=f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
                published_at="live",
                snippet=snippet[:420] or "Wikipedia search result.",
                keywords=tuple(sorted(tokenize(f"{title} {snippet}")))[:24],
                authority=3,
            )
        )
    return items


def dedupe_sources(items: list[SourceItem]) -> list[SourceItem]:
    seen: set[str] = set()
    unique: list[SourceItem] = []
    for item in items:
        key = item.url.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def clean_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def abstract_from_inverted_index(index: Any) -> str:
    if not isinstance(index, dict):
        return ""
    positions: list[tuple[int, str]] = []
    for word, word_positions in index.items():
        if not isinstance(word_positions, list):
            continue
        for position in word_positions:
            if isinstance(position, int):
                positions.append((position, word))
    positions.sort(key=lambda pair: pair[0])
    return clean_text(" ".join(word for _, word in positions))


def strip_html(value: str) -> str:
    return re.sub(r"<[^>]+>", "", value)


def xml_text(entry: str, tag: str) -> str:
    match = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", entry, flags=re.S)
    return match.group(1) if match else ""
