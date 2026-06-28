from __future__ import annotations

from .evidence_store import tokenize
from .models import Claim, SearchQuery
from .qwen_client import chat_json


QUERY_ALIASES = {
    "狗": "dog",
    "犬": "dog",
    "嗅觉": "sense of smell olfaction scent",
    "灵敏": "sensitive acute",
    "敏锐": "sensitive acute",
    "气味": "odor smell",
    "电瓶车": "electric bicycle e-bike",
    "电动车": "electric bicycle e-bike",
    "电动自行车": "electric bicycle e-bike",
    "自行车": "bicycle cycling cyclist",
    "单车": "bicycle cycling cyclist",
    "速度": "speed km/h mph",
    "更快": "faster speed comparison",
    "快": "faster speed comparison",
    "论文": "paper study",
    "模型": "model",
    "神经网络": "neural network",
    "卷积": "convolutional",
    "卷积神经网络": "CNN convolutional neural network",
    "循环神经网络": "RNN recurrent neural network",
    "基于": "based on derived from relationship",
    "优化": "optimized improved derived",
    "基准": "benchmark",
    "医院": "hospital clinical",
    "临床": "clinical deployment validation",
    "发布": "released announced",
    "开源": "open source",
    "取代": "replace limitations still used",
    "超过": "exceed outperform benchmark",
}


def generate_queries(claim: Claim) -> list[SearchQuery]:
    text = claim.text
    tokens = sorted(tokenize(text), key=len, reverse=True)[:8]
    compact = " ".join(tokens) if tokens else text
    expanded = expand_query_terms(text)
    llm_queries = generate_llm_queries(claim)
    templates = [
        text,
        compact,
        expanded,
        *llm_queries,
        f"{compact} evidence",
        f"{compact} source",
        f"{expanded} evidence",
        f"{expanded} fact check",
        f"{expanded} limitations contradiction",
    ]
    if claim.claim_type == "metric":
        templates.append(f"{compact} benchmark result")
        templates.append(f"{expanded} benchmark comparison")
    if claim.claim_type == "paper_finding":
        templates.append(f"{compact} paper")
        templates.append(f"{expanded} original paper")
    if "replace" in tokens or "取代" in text or "completely" in text.lower():
        templates.append(f"{expanded} still used limitations")
        templates.append(f"{expanded} not fully replaced")
    return [SearchQuery(claim_id=claim.id, query=q) for q in dedupe(templates)[:8]]


def expand_query_terms(text: str) -> str:
    additions = [alias for term, alias in QUERY_ALIASES.items() if term in text]
    token_text = " ".join(sorted(tokenize(text), key=len, reverse=True)[:8])
    parts = [text, token_text, *additions]
    return " ".join(part for part in parts if part).strip()


def dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        normalized = " ".join(value.split()).lower()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        result.append(value)
    return result


def generate_llm_queries(claim: Claim) -> list[str]:
    payload = chat_json(
        system_prompt=(
            "You generate concise web search queries for fact checking. "
            "Return strict JSON only."
        ),
        user_prompt=(
            "为下面断言生成 4 个适合公开网络检索的 query。"
            "要求：优先英文；保留核心实体；包含支持与反驳方向；不要生成完整段落。\n\n"
            f"断言：{claim.text}\n"
            f"断言类型：{claim.claim_type}\n\n"
            '返回格式：{"queries":["query 1","query 2"]}'
        ),
        timeout_seconds=8.0,
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("queries"), list):
        return []
    queries: list[str] = []
    for item in payload["queries"][:4]:
        query = " ".join(str(item).split())
        if 4 <= len(query) <= 160:
            queries.append(query)
    return queries
