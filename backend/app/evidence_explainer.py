from __future__ import annotations

from .models import EvidenceStance


def explain_evidence(
    stance: EvidenceStance,
    source_quality: int,
    relevance: int,
    freshness: int,
    source: str,
    published_at: str,
) -> tuple[str, list[str]]:
    reasons = [
        source_quality_reason(source_quality, source),
        relevance_reason(relevance, stance),
        freshness_reason(freshness, published_at),
        stance_reason(stance),
    ]
    summary = build_summary(stance, source_quality, relevance, freshness)
    return summary, reasons


def build_summary(stance: EvidenceStance, source_quality: int, relevance: int, freshness: int) -> str:
    if source_quality >= 4 and relevance >= 4 and stance == EvidenceStance.SUPPORT:
        return "High-value supporting evidence: authoritative, relevant, and directly usable."
    if source_quality >= 4 and relevance >= 4 and stance == EvidenceStance.REFUTE:
        return "High-value challenging evidence: authoritative and directly relevant to a key claim detail."
    if stance == EvidenceStance.PARTIAL:
        return "Contextual evidence: useful for part of the claim, but it does not settle every detail."
    if stance == EvidenceStance.INSUFFICIENT:
        return "Weak evidence: retained for transparency, but it should not drive the final verdict."
    if freshness <= 2:
        return "Relevant evidence with possible timeliness limitations."
    return "Usable evidence with moderate verification value."


def source_quality_reason(value: int, source: str) -> str:
    if value >= 5:
        return f"Source quality {value}/5: {source} is treated as a highly authoritative source."
    if value >= 4:
        return f"Source quality {value}/5: {source} is a generally credible source for this topic."
    if value == 3:
        return f"Source quality {value}/5: {source} is useful but should be cross-checked."
    return f"Source quality {value}/5: this source has limited authority for a firm conclusion."


def relevance_reason(value: int, stance: EvidenceStance) -> str:
    if value >= 5:
        return "Relevance 5/5: the evidence overlaps strongly with the claim's core entities or measurements."
    if value >= 4:
        return "Relevance 4/5: the evidence is closely related to the claim."
    if stance == EvidenceStance.PARTIAL:
        return "Relevance is partial: the evidence covers only some claim details."
    return f"Relevance {value}/5: the connection to the claim is limited."


def freshness_reason(value: int, published_at: str) -> str:
    if published_at == "live":
        return "Freshness is live: the source is a living reference page and may change over time."
    if value >= 4:
        return f"Freshness {value}/5: publication date {published_at} is recent enough for most checks."
    if value == 3:
        return f"Freshness {value}/5: publication date {published_at} is acceptable but not recent."
    return f"Freshness {value}/5: publication date {published_at} may be dated for fast-moving topics."


def stance_reason(stance: EvidenceStance) -> str:
    return {
        EvidenceStance.SUPPORT: "Stance: supports the claim or its main factual content.",
        EvidenceStance.REFUTE: "Stance: contradicts or materially constrains the claim.",
        EvidenceStance.PARTIAL: "Stance: supports only part of the claim or depends on context.",
        EvidenceStance.INSUFFICIENT: "Stance: does not provide enough direct information for the claim.",
    }[stance]
