from __future__ import annotations

from collections.abc import Iterable

from .document_fetcher import fetch_best_passages
from .evidence_explainer import explain_evidence
from .evidence_ranker import evidence_relevance_value, is_relevant_source, rank_evidence
from .evidence_store import SourceItem, search_sources
from .llm_retrieval import retrieve_llm_source_hints
from .models import Claim, Evidence, RetrievalMode, SearchQuery
from .online_retrieval import search_online_sources
from .stance_classifier import infer_stance
from .utils import freshness_score, stable_id


def build_evidence(claim: Claim, queries: Iterable[SearchQuery], mode: RetrievalMode) -> list[Evidence]:
    seen: set[str] = set()
    evidence: list[Evidence] = []
    fetched_pages = 0
    for index, query in enumerate(queries):
        for item in retrieve_sources(query.query, mode, include_online=index < 2):
            if item.url in seen:
                continue
            seen.add(item.url)
            candidate_items = [item]
            initial_relevant = is_relevant_source(claim, item)
            if not initial_relevant and mode != RetrievalMode.DEMO and fetched_pages < 1 and should_fetch_passage(item):
                passages = fetch_best_passages(claim, item, limit=1)
                fetched_pages += 1
                if passages:
                    candidate_items = passages
            for candidate in candidate_items:
                if not is_relevant_source(claim, candidate):
                    continue
                evidence.append(source_to_evidence(claim, candidate))
    if not evidence and mode != RetrievalMode.DEMO:
        for item in retrieve_llm_source_hints(claim):
            if item.url in seen:
                continue
            seen.add(item.url)
            candidate_items = [item]
            if should_fetch_passage(item):
                passages = fetch_best_passages(claim, item, limit=1)
                if passages:
                    candidate_items = passages
            for candidate in candidate_items:
                if is_relevant_source(claim, candidate):
                    evidence.append(source_to_evidence(claim, candidate))
    return rank_evidence(claim, evidence, limit=6)


def should_fetch_passage(item: SourceItem) -> bool:
    source = item.source.lower()
    if any(label in source for label in ("wikipedia", "pubmed", "arxiv", "semantic scholar", "openalex")):
        return False
    return True


def source_to_evidence(claim: Claim, item: SourceItem) -> Evidence:
    stance = infer_stance(claim, item)
    relevance = evidence_relevance_value(claim, item)
    freshness = freshness_score(item.published_at)
    quality_summary, quality_reasons = explain_evidence(
        stance=stance,
        source_quality=item.authority,
        relevance=relevance,
        freshness=freshness,
        source=item.source,
        published_at=item.published_at,
    )
    return Evidence(
        id=stable_id("ev", claim.id + item.url + item.snippet[:80]),
        claim_id=claim.id,
        title=item.title,
        source=item.source,
        url=item.url,
        published_at=item.published_at,
        snippet=item.snippet,
        stance=stance,
        source_quality=item.authority,
        relevance=relevance,
        freshness=freshness,
        quality_summary=quality_summary,
        quality_reasons=quality_reasons,
    )


def retrieve_sources(query: str, mode: RetrievalMode, include_online: bool = True) -> list[SourceItem]:
    local_items = search_sources(query, limit=3) if mode in {RetrievalMode.DEMO, RetrievalMode.HYBRID} else []
    online_items = (
        search_online_sources(query)
        if include_online and mode in {RetrievalMode.ONLINE, RetrievalMode.HYBRID}
        else []
    )
    if mode == RetrievalMode.ONLINE and not online_items:
        local_items = search_sources(query, limit=2)
    return local_items + online_items
