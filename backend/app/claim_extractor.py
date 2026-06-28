from __future__ import annotations

import re

from .models import Claim
from .qwen_client import chat_json
from .utils import stable_id


CLAIM_SPLIT_RE = re.compile(r"[.!?;\n]+|[。！？；]+")
COMPOUND_RE = re.compile(r",?\s+and\s+|,?\s+also\s+|,?\s+while\s+|，?并且|，?而且|，?同时")


def extract_claims(text: str) -> list[Claim]:
    rule_claims = extract_claims_with_rules(text)
    llm_claims = extract_claims_with_llm(text)
    if llm_claims:
        return reconcile_llm_claims(llm_claims, rule_claims)
    return rule_claims


def extract_claims_with_rules(text: str) -> list[Claim]:
    normalized_text = text.strip()
    raw_parts = [part.strip(" ,，:：。") for part in CLAIM_SPLIT_RE.split(text) if part.strip()]
    raw_parts = expand_compound_claims(raw_parts)
    claims: list[Claim] = []
    for part in raw_parts:
        if len(part) < 8:
            continue
        claim_type = classify_claim(part)
        importance = 5 if claim_type in {"metric", "paper_finding", "institution_statement"} else 4
        claims.append(
            Claim(
                id=stable_id("claim", part),
                text=part,
                claim_type=claim_type,
                importance=importance,
            )
        )
    if not claims and len(normalized_text) >= 8:
        claims.append(
            Claim(
                id=stable_id("claim", normalized_text),
                text=normalized_text,
                claim_type="general_statement",
                importance=4,
            )
        )
    return claims[:6]


def extract_claims_with_llm(text: str) -> list[Claim]:
    if len(text.strip()) < 8:
        return []
    payload = chat_json(
        system_prompt=(
            "You are a careful fact-checking claim extraction assistant. "
            "Extract atomic factual claims that can be verified. "
            "Return strict JSON only."
        ),
        user_prompt=(
            "从下面文本中抽取最多 6 条需要核验的原子断言。"
            "不要抽取标题、URL、纯观点、问题或无法核验的表达。"
            "必须保留原文中的关键限定词，例如机构名、模型名、论文名、时间、数字、百分比和否定词；"
            "不要把强断言改写成更弱、更宽泛的说法。"
            "claim_type 只能是 metric, paper_finding, institution_statement, "
            "causal_or_generalized, factual_statement, general_statement。"
            "importance 是 1 到 5 的整数。\n\n"
            '返回格式：{"claims":[{"text":"...","claim_type":"factual_statement","importance":4}]}\n\n'
            f"文本：\n{text[:12000]}"
        ),
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("claims"), list):
        return []

    claims: list[Claim] = []
    for item in payload["claims"]:
        if not isinstance(item, dict):
            continue
        claim_text = clean_claim_text(str(item.get("text") or ""))
        if len(claim_text) < 8:
            continue
        claim_type = str(item.get("claim_type") or classify_claim(claim_text))
        if claim_type not in {
            "metric",
            "paper_finding",
            "institution_statement",
            "causal_or_generalized",
            "factual_statement",
            "general_statement",
        }:
            claim_type = classify_claim(claim_text)
        importance = coerce_importance(item.get("importance"))
        claims.append(
            Claim(
                id=stable_id("claim", claim_text),
                text=claim_text,
                claim_type=claim_type,
                importance=importance,
            )
        )
    return dedupe_claims(claims)[:6]


def expand_compound_claims(parts: list[str]) -> list[str]:
    expanded: list[str] = []
    for part in parts:
        segments = [segment.strip(" ,，") for segment in COMPOUND_RE.split(part) if segment.strip(" ,，")]
        expanded.extend(segments or [part])
    return expanded


def clean_claim_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" ,，:：。")


def coerce_importance(value: object) -> int:
    try:
        number = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 4
    return max(1, min(5, number))


def dedupe_claims(claims: list[Claim]) -> list[Claim]:
    seen: set[str] = set()
    result: list[Claim] = []
    for claim in claims:
        key = claim.text.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(claim)
    return result


def reconcile_llm_claims(llm_claims: list[Claim], rule_claims: list[Claim]) -> list[Claim]:
    if not rule_claims:
        return llm_claims[:6]

    reconciled: list[Claim] = []
    for llm_claim in llm_claims:
        source_claim = closest_rule_claim(llm_claim, rule_claims)
        if source_claim and misses_protected_terms(llm_claim.text, source_claim.text):
            reconciled.append(source_claim)
        else:
            reconciled.append(llm_claim)
    return dedupe_claims(reconciled)[:6]


def closest_rule_claim(claim: Claim, candidates: list[Claim]) -> Claim | None:
    claim_terms = content_terms(claim.text)
    best: tuple[int, Claim] | None = None
    for candidate in candidates:
        candidate_terms = content_terms(candidate.text)
        overlap = len(claim_terms.intersection(candidate_terms))
        if best is None or overlap > best[0]:
            best = (overlap, candidate)
    if not best or best[0] == 0:
        return None
    return best[1]


def misses_protected_terms(candidate_text: str, source_text: str) -> bool:
    candidate = candidate_text.lower()
    missing = [term for term in protected_terms(source_text) if term.lower() not in candidate]
    return bool(missing)


def protected_terms(text: str) -> set[str]:
    terms = set(re.findall(r"\b[A-Z][A-Za-z0-9-]{1,}\b|\b[A-Z]{2,}\b|\b\d+(?:\.\d+)?%?\b", text))
    important_literals = (
        "Google",
        "OpenAI",
        "Meta",
        "Microsoft",
        "BERT",
        "GPT-4",
        "GPT",
        "RNN",
        "RAG",
        "Transformer",
        "MMLU",
        "谷歌",
        "医院",
        "临床",
        "完全",
        "全部",
        "没有",
        "不能",
        "超过",
        "第一",
    )
    for literal in important_literals:
        if literal.lower() in text.lower():
            terms.add(literal)
    return {term for term in terms if len(term) >= 2}


def content_terms(text: str) -> set[str]:
    return {term.lower() for term in re.findall(r"[A-Za-z0-9-]{2,}|[\u4e00-\u9fff]{2,}", text)}


def classify_claim(claim: str) -> str:
    lowered = claim.lower()
    if any(key in claim for key in ("超过", "提升", "%", "第一", "最高", "准确率", "分数")) or any(
        key in lowered for key in ("mmlu", "score", "benchmark", "sota")
    ):
        return "metric"
    if any(key in claim for key in ("论文", "提出", "证明", "发现", "表明")) or any(
        key in lowered for key in ("paper", "propose", "show", "demonstrate")
    ):
        return "paper_finding"
    if any(key in claim for key in ("医院", "公司", "机构", "发布", "开源", "部署")) or any(
        key in lowered for key in ("hospital", "company", "release", "deploy", "open source")
    ):
        return "institution_statement"
    if any(key in claim for key in ("导致", "因为", "取代", "依赖", "用于")) or any(
        key in lowered for key in ("replace", "because", "cause", "used for")
    ):
        return "causal_or_generalized"
    return "factual_statement"
