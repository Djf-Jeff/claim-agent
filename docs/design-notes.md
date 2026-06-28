# Design Notes

## Task Mapping

ClaimLens 对应任务三“多源信息核验助手”的核心要求：

- 抽取关键断言：`extract_claims`
- 多源检索证据：`search_sources`
- 评估证据质量、时效性和相关性：`source_quality`、`freshness`、`relevance`
- 给出可解释核验结论：`assess_claim`
- 生成带引用报告：`generate_report`

## Verification Strategy

系统采用断言级流水线：

1. 将长文本拆分为可核验断言。
2. 根据断言类型生成检索式。
3. 从证据源中召回候选材料。
4. 判断证据对断言的支持、反驳、部分支持或证据不足。
5. 综合来源权威性、相关性、时效性和证据冲突得到结论。

## Current MVP Boundary

当前版本使用内置证据库，保证 Demo 稳定可复现。后续可以替换或并联真实检索源：

- Semantic Scholar
- arXiv
- Crossref
- Wikipedia
- 新闻搜索 API
- 用户上传 PDF 或网页

当前实现已经提供三种模式：

- `demo`：只使用内置证据库，适合录屏。
- `online`：只使用公开在线来源，结果更真实但受网络影响。
- `hybrid`：同时使用内置证据库和在线来源，作为默认模式。

## Retrieval Upgrade

The online retrieval layer now combines multiple no-key sources:

- keyless general web search fallback through `web_search.py`
- OpenAlex
- Semantic Scholar
- arXiv
- Wikipedia
- curated high-quality references for selected common claims

The `web_search.py` provider is intentionally isolated. When a production search API key is available, a Brave/Bing/Tavily provider can be added without changing the rest of the pipeline.

## Query And Passage Extraction

The query planner now generates multiple query variants for each claim:

- original claim text
- compact keyword query
- Chinese-to-English expanded query for common terms
- evidence-oriented query
- fact-check and contradiction-oriented query

The document fetcher can fetch HTML pages, clean boilerplate, split text into passages, and keep the passages that overlap most with the claim. To keep latency acceptable, page fetching is bounded by timeout, page size, and per-claim fetch count.

## Evidence Ranking And Stance

The evidence layer is split into two stages:

- `evidence_ranker.py` filters and orders evidence using token overlap, core entity coverage, numeric signals, source quality, and domain-specific comparison checks.
- `stance_classifier.py` assigns `support`, `refute`, `partial`, or `insufficient` using layered heuristics for overclaims, limitation language, comparison claims, negation, and strong overlap.

This separation makes it easier to later replace stance heuristics with a Qwen/LLM-based classifier without rewriting retrieval or scoring.

## Future Work

- 接入大模型进行更鲁棒的断言抽取和自然语言推理。
- 加入证据冲突可视化图谱。
- 支持 PDF、Markdown、网页链接等多种输入。
- 允许用户反馈证据是否有用，并动态调整检索策略。
- 导出 PDF/Markdown 格式核验报告。
