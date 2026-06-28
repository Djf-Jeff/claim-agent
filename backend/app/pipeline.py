from __future__ import annotations

from collections.abc import Callable
from typing import List

from .claim_extractor import extract_claims
from .document_fetcher import fetch_url_text
from .evidence_builder import build_evidence
from .models import AgentStep, ClaimAssessment, RetrievalMode, VerifyResponse
from .qwen_client import is_qwen_enabled
from .query_planner import generate_queries
from .report_generator import generate_report
from .scoring import assess_claim


StepCallback = Callable[[AgentStep], None]


def run_verification(
    text: str,
    mode: RetrievalMode = RetrievalMode.HYBRID,
    source_url: str | None = None,
    on_step: StepCallback | None = None,
) -> VerifyResponse:
    input_text = prepare_input_text(text, source_url)
    steps: List[AgentStep] = []
    add_step(steps, AgentStep(name="Parse input", status="done", detail="Read the user text and prepare claim-level verification."), on_step)
    if source_url:
        source_status = "fetched and appended" if input_text.strip() != text.strip() else "could not be fetched"
        add_step(steps, AgentStep(name="Parse input", status="done", detail=f"Source URL was {source_status}: {source_url}"), on_step)
    llm_detail = (
        "Qwen enhancement is enabled for claim extraction and evidence stance classification."
        if is_qwen_enabled()
        else "Qwen enhancement is not configured; using deterministic rules."
    )
    add_step(steps, AgentStep(name="LLM enhancement", status="done", detail=llm_detail), on_step)
    claims = extract_claims(input_text)
    add_step(steps, AgentStep(name="Extract claims", status="done", detail=f"Identified {len(claims)} verifiable claims."), on_step)

    assessments: list[ClaimAssessment] = []
    query_count = 0
    evidence_count = 0
    for claim in claims:
        queries = generate_queries(claim)
        query_count += len(queries)
        add_step(steps, AgentStep(name="Generate queries", status="done", detail=f"Generated {len(queries)} retrieval queries for claim: {claim.text}"), on_step)
        evidence = build_evidence(claim, queries, mode)
        evidence_count += len(evidence)
        add_step(steps, AgentStep(name="Retrieve evidence", status="done", detail=f"Retrieved {len(evidence)} candidate evidence items for claim: {claim.text}"), on_step)
        assessments.append(assess_claim(claim, queries, evidence))
        add_step(steps, AgentStep(name="Assess evidence", status="done", detail=f"Assessed evidence and produced a verdict for claim: {claim.text}"), on_step)

    mode_label = {
        RetrievalMode.DEMO: "demo evidence store",
        RetrievalMode.ONLINE: "online sources",
        RetrievalMode.HYBRID: "demo evidence store and online sources",
    }[mode]
    add_step(
        steps,
        AgentStep(
            name="Write report",
            status="done",
            detail=f"Generated a claim-level report with citations from {mode_label}; {query_count} queries and {evidence_count} evidence items were used.",
        ),
        on_step,
    )
    return VerifyResponse(
        input_text=input_text,
        retrieval_mode=mode,
        claims=claims,
        assessments=assessments,
        report_markdown=generate_report(assessments),
        steps=steps,
    )


def prepare_input_text(text: str, source_url: str | None = None) -> str:
    parts = [text.strip()] if text.strip() else []
    if source_url:
        fetched_text = fetch_url_text(source_url)
        if fetched_text:
            parts.append(fetched_text)
    return "\n\n".join(parts).strip()


def add_step(steps: list[AgentStep], step: AgentStep, on_step: StepCallback | None = None) -> None:
    steps.append(step)
    if on_step:
        on_step(step)
