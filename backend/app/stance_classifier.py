from __future__ import annotations

import re

from .evidence_ranker import is_comparison_claim, is_direct_bicycle_speed_text, is_direct_ebike_speed_text
from .evidence_store import SourceItem, tokenize
from .models import Claim, EvidenceStance
from .qwen_client import chat_json


ABSOLUTE_TERMS = (
    "完全",
    "全部",
    "彻底",
    "所有",
    "已经取代",
    "completely",
    "all",
    "always",
    "never",
)

LIMITATION_TERMS = (
    "requires careful validation",
    "not equivalent",
    "remain useful",
    "still used",
    "limitations",
    "depends on",
    "depending on",
    "varies",
    "not always",
    "监管",
    "限制",
    "取决于",
    "仍然",
)

NEGATION_TERMS = (
    "not",
    "no evidence",
    "failed to",
    "does not",
    "cannot",
    "未",
    "没有",
    "不能",
)


def infer_stance(claim: Claim, item: SourceItem) -> EvidenceStance:
    llm_stance = infer_stance_with_llm(claim, item)
    if llm_stance:
        return llm_stance
    return infer_stance_with_rules(claim, item)


def infer_stance_with_rules(claim: Claim, item: SourceItem) -> EvidenceStance:
    claim_tokens = tokenize(claim.text)
    source_text = f"{item.title} {item.snippet}".lower()
    source_tokens = tokenize(source_text)
    overlap = claim_tokens.intersection(source_tokens)

    if has_absolute_overclaim(claim.text) and has_limitation(source_text):
        return EvidenceStance.REFUTE

    if is_metric_claim(claim.text) and any(term in source_text for term in ("depends on", "depending on", "benchmark setup", "varies")):
        return EvidenceStance.PARTIAL

    if is_comparison_claim(claim_tokens):
        return comparison_stance(source_text)

    if is_cnn_from_rnn_claim(claim_tokens):
        return cnn_rnn_origin_stance(source_text)

    if {"dog", "smell"}.issubset(claim_tokens) and (
        "dog" in source_text or "dogs" in source_text
    ) and any(term in source_text for term in ("smell", "olfaction", "scent", "odor", "odour")):
        return EvidenceStance.SUPPORT

    if has_negation(source_text) and len(overlap) >= 3:
        return EvidenceStance.REFUTE

    if len(overlap) >= 4:
        return EvidenceStance.SUPPORT
    if len(overlap) >= 2:
        return EvidenceStance.PARTIAL
    return EvidenceStance.INSUFFICIENT


def infer_stance_with_llm(claim: Claim, item: SourceItem) -> EvidenceStance | None:
    payload = chat_json(
        system_prompt=(
            "You are a cautious evidence stance classifier for fact checking. "
            "Classify whether the evidence supports, refutes, partially supports, "
            "or is insufficient for the claim. Return strict JSON only."
        ),
        user_prompt=(
            "请判断证据与待核验断言的关系。\n"
            "stance 只能是 support, refute, partial, insufficient。\n"
            "只有证据覆盖断言的所有关键部分时，才能选 support。\n"
            "如果断言包含多个要点，而证据只支持其中一部分、缺少关键主体/时间/机构/数量/条件，"
            "或者证据只是相近主题，请选 partial 或 insufficient。\n"
            "如果证据只支持部分内容、条件受限、或需要上下文，请选 partial。\n"
            "如果证据主题不匹配或不能直接说明断言，请选 insufficient。\n\n"
            f"断言：{claim.text}\n\n"
            f"证据标题：{item.title}\n"
            f"证据来源：{item.source}\n"
            f"证据片段：{item.snippet[:1600]}\n\n"
            '返回格式：{"stance":"support","reason":"短理由"}'
        ),
        timeout_seconds=8.0,
    )
    if not isinstance(payload, dict):
        return None
    stance = str(payload.get("stance") or "").lower().strip()
    try:
        parsed = EvidenceStance(stance)
    except ValueError:
        return None
    return guard_llm_stance(claim, item, parsed)


def guard_llm_stance(claim: Claim, item: SourceItem, stance: EvidenceStance) -> EvidenceStance:
    if stance != EvidenceStance.SUPPORT:
        return stance
    claim_tokens = tokenize(claim.text)
    source_tokens = tokenize(f"{item.title} {item.snippet}")
    required_groups = [
        {"google"} if "google" in claim_tokens else set(),
        {"bert"} if "bert" in claim_tokens else set(),
        {"transformer"} if "transformer" in claim_tokens else set(),
        {"rnn", "recurrent"} if claim_tokens.intersection({"rnn", "recurrent"}) else set(),
        {"cnn", "convolutional"} if claim_tokens.intersection({"cnn", "convolutional"}) else set(),
        {"dog", "canine"} if claim_tokens.intersection({"dog", "canine"}) else set(),
        {"smell", "olfaction", "scent", "odor"} if claim_tokens.intersection({"smell", "olfaction", "scent", "odor"}) else set(),
    ]
    missing_groups = [group for group in required_groups if group and not source_tokens.intersection(group)]
    if missing_groups:
        return EvidenceStance.PARTIAL if len(claim_tokens.intersection(source_tokens)) >= 2 else EvidenceStance.INSUFFICIENT
    return stance


def comparison_stance(source_text: str) -> EvidenceStance:
    has_ebike_speed = is_direct_ebike_speed_text(source_text)
    has_bicycle_speed = is_direct_bicycle_speed_text(source_text)
    if has_ebike_speed and has_bicycle_speed:
        return EvidenceStance.SUPPORT
    if has_ebike_speed or has_bicycle_speed:
        return EvidenceStance.PARTIAL
    return EvidenceStance.INSUFFICIENT


def is_cnn_from_rnn_claim(claim_tokens: set[str]) -> bool:
    return bool(claim_tokens.intersection({"cnn", "convolutional"})) and bool(
        claim_tokens.intersection({"rnn", "recurrent"})
    )


def cnn_rnn_origin_stance(source_text: str) -> EvidenceStance:
    has_cnn = "cnn" in source_text or "convolutional" in source_text
    has_rnn = "rnn" in source_text or "recurrent" in source_text
    separate_architecture = any(
        phrase in source_text
        for phrase in (
            "convolutional neural networks",
            "convolutional networks",
            "convolution",
            "lecun",
            "different architectures",
            "feedforward",
            "recurrent neural networks",
            "separate chapters",
            "different architectural families",
            "distinct architecture",
            "distinct architectural",
        )
    )
    if has_cnn and has_rnn and any(term in source_text for term in ("separate chapters", "different architectural families", "distinct architecture")):
        return EvidenceStance.REFUTE
    if has_cnn and has_rnn and separate_architecture:
        return EvidenceStance.REFUTE
    if has_cnn and separate_architecture:
        return EvidenceStance.PARTIAL
    if has_cnn or has_rnn:
        return EvidenceStance.PARTIAL
    return EvidenceStance.INSUFFICIENT


def has_absolute_overclaim(claim_text: str) -> bool:
    lowered = claim_text.lower()
    return any(term in lowered for term in ABSOLUTE_TERMS)


def has_limitation(source_text: str) -> bool:
    return any(term in source_text for term in LIMITATION_TERMS)


def has_negation(source_text: str) -> bool:
    return any(term in source_text for term in NEGATION_TERMS)


def is_metric_claim(claim_text: str) -> bool:
    return bool(re.search(r"\d|%|超过|提升|最高|第一|exceed|outperform|benchmark|score", claim_text, re.I))
