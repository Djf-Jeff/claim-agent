from __future__ import annotations

from .models import ClaimAssessment, Evidence, EvidenceStance, Verdict


def verdict_label(verdict: Verdict) -> str:
    return {
        Verdict.VERIFIED: "可信",
        Verdict.MOSTLY_SUPPORTED: "基本可信",
        Verdict.PARTIALLY_SUPPORTED: "部分可信",
        Verdict.INSUFFICIENT: "证据不足",
        Verdict.LIKELY_FALSE: "可能错误",
    }[verdict]


def generate_report(assessments: list[ClaimAssessment]) -> str:
    if not assessments:
        return (
            "# 多源信息核验报告\n\n"
            "未抽取到可核验断言。请尽量输入包含明确事实、数据、来源或事件的文本。"
        )
    source_index = build_source_index(assessments)
    lines = [
        "# 多源信息核验报告",
        "",
        "## 摘要",
        f"- 核验断言数：{len(assessments)}",
        f"- 平均置信度：{average_confidence(assessments)}%",
        f"- 结论分布：{verdict_mix(assessments)}",
        "",
    ]
    for index, assessment in enumerate(assessments, 1):
        support = by_stance(assessment.evidence, EvidenceStance.SUPPORT)
        challenge = [
            *by_stance(assessment.evidence, EvidenceStance.REFUTE),
            *by_stance(assessment.evidence, EvidenceStance.PARTIAL),
        ]
        insufficient = by_stance(assessment.evidence, EvidenceStance.INSUFFICIENT)
        lines.extend(
            [
                f"## 断言 {index}：{assessment.claim.text}",
                f"- 断言类型：{claim_type_label(assessment.claim.claim_type)}",
                f"- 核验结论：{verdict_label(assessment.verdict)}",
                f"- 置信度：{assessment.confidence}%",
                f"- 结论解释：{translate_rationale(assessment.rationale)}",
                f"- 检索式：{', '.join(query.query for query in assessment.queries)}",
                "",
                "### 支持证据",
            ]
        )
        append_evidence(lines, support, "未找到直接支持证据。", source_index)
        lines.append("")
        lines.append("### 反驳证据与限制")
        append_evidence(lines, challenge, "未发现明确反驳证据或限制性证据。", source_index)
        lines.append("")
        lines.append("### 信息不足或弱证据")
        append_evidence(lines, insufficient, "未保留低相关证据。", source_index)
        lines.append("")
    append_sources(lines, source_index)
    return "\n".join(lines).strip()


def by_stance(evidence: list[Evidence], stance: EvidenceStance) -> list[Evidence]:
    return [ev for ev in evidence if ev.stance == stance]


def append_evidence(lines: list[str], evidence: list[Evidence], empty_text: str, source_index: dict[str, tuple[str, Evidence]]) -> None:
    if not evidence:
        lines.append(f"- {empty_text}")
        return

    for ev in evidence[:4]:
        citation = citation_id(ev, source_index)
        lines.append(
            f"- [{citation}] [{stance_label(ev.stance)}] {ev.title}（{ev.source}，{ev.published_at}）"
            f"来源质量={ev.source_quality}/5，相关性={ev.relevance}/5，时效性={ev.freshness}/5"
        )
        lines.append(f"  - 证据摘录：{ev.snippet}")
        if ev.url:
            lines.append(f"  - 来源链接：{ev.url}")
        if ev.quality_summary:
            lines.append(f"  - 质量说明：{translate_quality(ev.quality_summary)}")
        for reason in ev.quality_reasons[:4]:
            lines.append(f"    - {translate_quality(reason)}")


def average_confidence(assessments: list[ClaimAssessment]) -> int:
    if not assessments:
        return 0
    return round(sum(item.confidence for item in assessments) / len(assessments))


def verdict_mix(assessments: list[ClaimAssessment]) -> str:
    counts: dict[str, int] = {}
    for assessment in assessments:
        label = verdict_label(assessment.verdict)
        counts[label] = counts.get(label, 0) + 1
    return ", ".join(f"{label}: {count}" for label, count in counts.items())


def build_source_index(assessments: list[ClaimAssessment]) -> dict[str, tuple[str, Evidence]]:
    sources: dict[str, tuple[str, Evidence]] = {}
    for assessment in assessments:
        for ev in assessment.evidence:
            key = str(ev.url or ev.title)
            if key not in sources:
                sources[key] = (f"S{len(sources) + 1}", ev)
    return sources


def citation_id(ev: Evidence, source_index: dict[str, tuple[str, Evidence]]) -> str:
    key = str(ev.url or ev.title)
    return source_index.get(key, ("S?", ev))[0]


def append_sources(lines: list[str], sources: dict[str, tuple[str, Evidence]]) -> None:
    if not sources:
        return
    lines.append("## 来源列表")
    for citation, ev in sources.values():
        lines.append(f"- [{citation}] {ev.title}。{ev.source}。发布/更新：{ev.published_at}。{ev.url or '无链接'}")


def claim_type_label(claim_type: str) -> str:
    return {
        "metric": "数据指标",
        "paper_finding": "论文结论",
        "institution_statement": "机构/产品声明",
        "causal_or_generalized": "因果/泛化判断",
        "factual_statement": "事实陈述",
        "general_statement": "综合陈述",
    }.get(claim_type, claim_type)


def stance_label(stance: EvidenceStance) -> str:
    return {
        EvidenceStance.SUPPORT: "支持",
        EvidenceStance.REFUTE: "反驳",
        EvidenceStance.PARTIAL: "部分支持",
        EvidenceStance.INSUFFICIENT: "证据不足",
    }[stance]


def translate_rationale(text: str) -> str:
    mapping = {
        "Not enough directly relevant and traceable evidence was found.": "未找到足够直接相关且可追溯的证据。",
        "Retrieved sources were traceable but did not directly support or refute the claim.": "检索到的来源可追溯，但未能直接支持或反驳该断言。",
        "High-quality evidence constrains or contradicts a key part of the claim.": "高质量证据限制或反驳了该断言的关键部分。",
        "Multiple directly relevant sources support the claim with no strong contradiction.": "多条直接相关来源支持该断言，且未发现强反驳证据。",
        "The evidence mostly supports the claim, though some details may depend on context.": "证据整体上支持该断言，但部分细节仍依赖具体语境。",
        "Available evidence supports the claim indirectly or in parts; context still matters.": "现有证据只能间接或部分支持该断言，仍需结合语境理解。",
        "The evidence supports only part of the claim or contains visible tension.": "证据仅支持断言的一部分，或不同证据之间存在明显张力。",
        "Evidence was relevant but too weak or indirect for a firm conclusion.": "证据与断言相关，但强度或直接性不足，无法得出明确结论。",
    }
    return mapping.get(text, text)


def translate_quality(text: str) -> str:
    replacements = {
        "High-value supporting evidence: authoritative, relevant, and directly usable.": "高价值支持证据：来源权威、相关性高，可直接用于核验。",
        "High-value challenging evidence: authoritative and directly relevant to a key claim detail.": "高价值反驳证据：来源权威，并直接触及断言关键细节。",
        "Contextual evidence: useful for part of the claim, but it does not settle every detail.": "语境性证据：对断言部分内容有帮助，但不能覆盖所有细节。",
        "Weak evidence: retained for transparency, but it should not drive the final verdict.": "弱证据：为保持透明而保留，但不应主导最终结论。",
        "Relevant evidence with possible timeliness limitations.": "相关证据，但可能存在时效性限制。",
        "Usable evidence with moderate verification value.": "可用证据，具有中等核验价值。",
        "Stance: supports the claim or its main factual content.": "立场：支持该断言或其主要事实内容。",
        "Stance: contradicts or materially constrains the claim.": "立场：反驳或实质性限制该断言。",
        "Stance: supports only part of the claim or depends on context.": "立场：只支持断言的一部分，或需要结合语境。",
        "Stance: does not provide enough direct information for the claim.": "立场：未提供足够直接的信息来判断该断言。",
    }
    for english, chinese in replacements.items():
        text = text.replace(english, chinese)
    text = text.replace("Source quality", "来源质量")
    text = text.replace("Relevance", "相关性")
    text = text.replace("Freshness", "时效性")
    text = text.replace("publication date", "发布时间")
    text = text.replace("Published/updated", "发布/更新")
    text = text.replace("is treated as a highly authoritative source.", "被视为高权威来源。")
    text = text.replace("is a generally credible source for this topic.", "通常是该主题下较可信的来源。")
    text = text.replace("is useful but should be cross-checked.", "有参考价值，但仍建议交叉验证。")
    text = text.replace("this source has limited authority for a firm conclusion.", "来源权威性有限，不宜单独支撑强结论。")
    text = text.replace("the evidence overlaps strongly with the claim's core entities or measurements.", "证据与断言的核心实体或指标高度重合。")
    text = text.replace("the evidence is closely related to the claim.", "证据与断言高度相关。")
    text = text.replace("the evidence covers only some claim details.", "证据只覆盖断言的部分细节。")
    text = text.replace("the connection to the claim is limited.", "证据与断言的关联较弱。")
    text = text.replace("is recent enough for most checks.", "对多数核验场景仍较新。")
    text = text.replace("is acceptable but not recent.", "可以接受，但并不算新。")
    text = text.replace("may be dated for fast-moving topics.", "对于快速变化主题可能偏旧。")
    text = text.replace("the source is a living reference page and may change over time.", "该来源是动态页面，内容可能随时间变化。")
    return text
