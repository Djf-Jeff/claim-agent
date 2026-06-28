from __future__ import annotations

from .evidence_store import SourceItem, tokenize
from .models import Claim
from .qwen_client import chat_json


def retrieve_llm_source_hints(claim: Claim, limit: int = 3) -> list[SourceItem]:
    payload = chat_json(
        system_prompt=(
            "You provide source discovery hints for a fact-checking system. "
            "Do not invent unverifiable citations. Prefer well-known papers, textbooks, "
            "encyclopedias, or official documentation. Return strict JSON only."
        ),
        user_prompt=(
            "如果普通搜索没有找到足够证据，请为下面断言给出最多 3 条可核验的来源线索。"
            "每条必须包含 title, source, url, snippet, stance_hint。"
            "url 可以是权威页面、论文页面、百科页面或搜索页；不要给不存在的 DOI。"
            "stance_hint 只能是 support, refute, partial, insufficient。\n\n"
            f"断言：{claim.text}\n\n"
            '返回格式：{"sources":[{"title":"...","source":"...","url":"https://...",'
            '"published_at":"unknown","snippet":"...","stance_hint":"refute"}]}'
        ),
        timeout_seconds=12.0,
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("sources"), list):
        return []

    items: list[SourceItem] = []
    for row in payload["sources"][:limit]:
        if not isinstance(row, dict):
            continue
        title = clean(row.get("title"))
        source = clean(row.get("source")) or "Qwen source hint"
        url = clean(row.get("url"))
        snippet = clean(row.get("snippet"))
        published_at = clean(row.get("published_at")) or "unknown"
        if not title or not snippet or not url.startswith(("http://", "https://")):
            continue
        items.append(
            SourceItem(
                title=title,
                source=f"Qwen source hint / {source}",
                url=url,
                published_at=published_at,
                snippet=snippet,
                keywords=tuple(sorted(tokenize(f"{title} {snippet}")))[:24],
                authority=3,
            )
        )
    return items


def clean(value: object) -> str:
    return " ".join(str(value or "").split())
