from __future__ import annotations

from .models import Claim, ClaimAssessment, Evidence, EvidenceStance, SearchQuery, Verdict


def assess_claim(claim: Claim, queries: list[SearchQuery], evidence: list[Evidence]) -> ClaimAssessment:
    if not evidence:
        return ClaimAssessment(
            claim=claim,
            queries=queries,
            evidence=evidence,
            verdict=Verdict.INSUFFICIENT,
            confidence=35,
            rationale="Not enough directly relevant and traceable evidence was found.",
        )

    support_score = sum(weight(ev) for ev in evidence if ev.stance == EvidenceStance.SUPPORT)
    partial_score = sum(weight(ev) for ev in evidence if ev.stance == EvidenceStance.PARTIAL)
    refute_score = sum(weight(ev) for ev in evidence if ev.stance == EvidenceStance.REFUTE)
    usable_score = support_score + partial_score * 0.55 + refute_score

    support_count = count(evidence, EvidenceStance.SUPPORT)
    partial_count = count(evidence, EvidenceStance.PARTIAL)
    refute_count = count(evidence, EvidenceStance.REFUTE)
    high_quality_count = sum(1 for ev in evidence if ev.source_quality >= 4 and ev.relevance >= 4)

    if usable_score <= 0:
        return ClaimAssessment(
            claim=claim,
            queries=queries,
            evidence=evidence,
            verdict=Verdict.INSUFFICIENT,
            confidence=40,
            rationale="Retrieved sources were traceable but did not directly support or refute the claim.",
        )

    support_ratio = (support_score + partial_score * 0.55) / usable_score
    refute_ratio = refute_score / usable_score

    if refute_ratio >= 0.6 and refute_count > 0:
        verdict = Verdict.LIKELY_FALSE
        confidence = bounded_confidence(62 + refute_ratio * 28 + high_quality_count * 3)
        rationale = "High-quality evidence constrains or contradicts a key part of the claim."
    elif support_count >= 2 and support_ratio >= 0.78:
        verdict = Verdict.VERIFIED
        confidence = bounded_confidence(72 + support_ratio * 20 + min(high_quality_count, 3) * 3)
        rationale = "Multiple directly relevant sources support the claim with no strong contradiction."
    elif support_count >= 1 and support_ratio >= 0.68:
        verdict = Verdict.MOSTLY_SUPPORTED
        confidence = bounded_confidence(64 + support_ratio * 18 + min(high_quality_count, 2) * 3)
        rationale = "The evidence mostly supports the claim, though some details may depend on context."
    elif partial_count > 0 and support_ratio >= 0.55:
        verdict = Verdict.MOSTLY_SUPPORTED
        confidence = bounded_confidence(58 + support_ratio * 16 + min(high_quality_count, 2) * 2, cap=82)
        rationale = "Available evidence supports the claim indirectly or in parts; context still matters."
    elif support_ratio >= 0.45:
        verdict = Verdict.PARTIALLY_SUPPORTED
        confidence = bounded_confidence(48 + support_ratio * 18, cap=76)
        rationale = "The evidence supports only part of the claim or contains visible tension."
    else:
        verdict = Verdict.INSUFFICIENT
        confidence = 45
        rationale = "Evidence was relevant but too weak or indirect for a firm conclusion."

    return ClaimAssessment(
        claim=claim,
        queries=queries,
        evidence=evidence,
        verdict=verdict,
        confidence=confidence,
        rationale=rationale,
    )


def weight(ev: Evidence) -> float:
    return ev.source_quality * 0.4 + ev.relevance * 0.45 + ev.freshness * 0.15


def count(evidence: list[Evidence], stance: EvidenceStance) -> int:
    return sum(1 for ev in evidence if ev.stance == stance)


def bounded_confidence(value: float, cap: int = 96) -> int:
    return max(35, min(cap, int(round(value))))
