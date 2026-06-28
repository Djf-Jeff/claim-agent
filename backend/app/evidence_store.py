from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, List


@dataclass(frozen=True)
class SourceItem:
    title: str
    source: str
    url: str
    published_at: str
    snippet: str
    keywords: tuple[str, ...]
    authority: int


SOURCES: list[SourceItem] = [
    SourceItem(
        title="Attention Is All You Need",
        source="NeurIPS Proceedings",
        url="https://papers.nips.cc/paper/7181-attention-is-all-you-need",
        published_at="2017",
        snippet=(
            "The Transformer architecture was introduced by researchers from Google "
            "in the paper 'Attention Is All You Need'."
        ),
        keywords=("transformer", "attention", "google", "vaswani", "2017", "paper"),
        authority=5,
    ),
    SourceItem(
        title="BERT: Pre-training of Deep Bidirectional Transformers",
        source="arXiv",
        url="https://arxiv.org/abs/1810.04805",
        published_at="2018",
        snippet=(
            "BERT is a Transformer-based language representation model released by "
            "Google AI Language."
        ),
        keywords=("bert", "transformer", "google", "pre-training", "nlp"),
        authority=5,
    ),
    SourceItem(
        title="An Empirical Evaluation of Generic Convolutional and Recurrent Networks",
        source="arXiv",
        url="https://arxiv.org/abs/1803.01271",
        published_at="2018",
        snippet=(
            "Recurrent networks remain useful baselines in sequence modeling, while "
            "attention-based and convolutional architectures can outperform them in many tasks."
        ),
        keywords=("rnn", "recurrent", "sequence", "baseline", "transformer"),
        authority=4,
    ),
    SourceItem(
        title="Large Language Models Encode Clinical Knowledge",
        source="Nature",
        url="https://www.nature.com/articles/s41586-023-06291-2",
        published_at="2023",
        snippet=(
            "The study evaluates medical question answering and emphasizes that clinical "
            "deployment requires careful validation and oversight."
        ),
        keywords=("medical", "clinical", "hospital", "llm", "med-palm", "validation"),
        authority=5,
    ),
    SourceItem(
        title="GPT-4 Technical Report",
        source="OpenAI",
        url="https://arxiv.org/abs/2303.08774",
        published_at="2023",
        snippet=(
            "GPT-4 reports strong performance across professional and academic benchmarks, "
            "including MMLU, but exact comparisons depend on benchmark setup."
        ),
        keywords=("gpt-4", "mmlu", "benchmark", "technical report", "performance"),
        authority=5,
    ),
    SourceItem(
        title="Measuring Massive Multitask Language Understanding",
        source="ICLR",
        url="https://arxiv.org/abs/2009.03300",
        published_at="2021",
        snippet=(
            "MMLU is a benchmark covering 57 tasks across STEM, humanities, social sciences, "
            "and other domains."
        ),
        keywords=("mmlu", "benchmark", "language model", "evaluation"),
        authority=5,
    ),
    SourceItem(
        title="Llama 3 Model Card",
        source="Meta AI",
        url="https://llama.meta.com/docs/model-cards-and-prompt-formats/meta-llama-3/",
        published_at="2024",
        snippet=(
            "Meta reports benchmark results for Llama 3 models and describes intended use, "
            "limitations, and responsible deployment guidance."
        ),
        keywords=("llama", "meta", "benchmark", "mmlu", "model card"),
        authority=4,
    ),
    SourceItem(
        title="AlphaFold Protein Structure Database",
        source="EMBL-EBI",
        url="https://alphafold.ebi.ac.uk/",
        published_at="2021",
        snippet=(
            "The AlphaFold database provides predicted protein structures and supports "
            "biological research, but predictions are not equivalent to all experimental validation."
        ),
        keywords=("alphafold", "protein", "structure", "database", "biology"),
        authority=5,
    ),
    SourceItem(
        title="Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
        source="NeurIPS Proceedings",
        url="https://papers.nips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html",
        published_at="2020",
        snippet=(
            "RAG combines parametric generation with non-parametric retrieval for "
            "knowledge-intensive tasks."
        ),
        keywords=("rag", "retrieval", "generation", "knowledge", "nlp"),
        authority=5,
    ),
    SourceItem(
        title="CS231n: Convolutional Neural Networks for Visual Recognition",
        source="Stanford CS231n",
        url="https://cs231n.github.io/convolutional-networks/",
        published_at="live",
        snippet=(
            "Convolutional neural networks are neural networks specialized for processing "
            "grid-like data such as images, using convolutional layers, local receptive "
            "fields, parameter sharing, and spatial structure. They are presented as a "
            "distinct architecture from recurrent neural networks."
        ),
        keywords=("cnn", "convolutional", "neural", "network", "vision", "images", "architecture"),
        authority=5,
    ),
    SourceItem(
        title="Deep Learning Book: Sequence Modeling Recurrent and Recursive Nets",
        source="MIT Press",
        url="https://www.deeplearningbook.org/contents/rnn.html",
        published_at="2016",
        snippet=(
            "Recurrent neural networks are a family of neural networks for processing "
            "sequential data. The Deep Learning Book treats convolutional networks and "
            "recurrent networks in separate chapters as different architectural families."
        ),
        keywords=("rnn", "recurrent", "neural", "network", "sequence", "architecture", "cnn", "convolutional"),
        authority=5,
    ),
]


def tokenize(text: str) -> set[str]:
    lowered = text.lower()
    tokens = {t for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", lowered) if len(t) > 1}
    tokens.update({t for t in re.findall(r"[\u4e00-\u9fff]{2,}", text) if len(t) > 1})
    if "dogs" in tokens:
        tokens.add("dog")
    if "canines" in tokens:
        tokens.add("canine")
    if "bicycles" in tokens:
        tokens.add("bicycle")
    if "bikes" in tokens:
        tokens.add("bike")
    if "cyclists" in tokens:
        tokens.add("cyclist")
    if "faster" in tokens:
        tokens.add("speed")
    if "speeds" in tokens:
        tokens.add("speed")
    if "recurrent" in tokens:
        tokens.add("rnn")
    if "replaced" in tokens or "replace" in tokens:
        tokens.add("replace")
    if "e" in tokens and "bike" in tokens:
        tokens.add("ebike")
    if "e-bike" in lowered or "e-bikes" in lowered or "electric bicycle" in lowered or "electric bicycles" in lowered:
        tokens.add("ebike")
        tokens.add("electric")
        tokens.add("bicycle")
    if "odors" in tokens:
        tokens.add("odor")
    if "odours" in tokens:
        tokens.add("odour")
    cn_aliases = {
        "模型": ("model",),
        "架构": ("architecture",),
        "神经网络": ("neural", "network"),
        "卷积": ("convolutional",),
        "卷积神经网络": ("cnn", "convolutional", "neural", "network"),
        "循环神经网络": ("rnn", "recurrent", "neural", "network"),
        "基于": ("based",),
        "优化": ("optimized", "derived"),
        "而来": ("derived",),
        "论文": ("paper",),
        "医院": ("hospital",),
        "临床": ("clinical",),
        "数据集": ("dataset",),
        "基准": ("benchmark",),
        "超过": ("exceed",),
        "取代": ("replace",),
        "谷歌": ("google",),
        "人工智能": ("ai", "artificial", "intelligence"),
        "蛋白质": ("protein",),
        "狗": ("dog",),
        "犬": ("dog",),
        "嗅觉": ("smell", "olfaction", "scent"),
        "气味": ("smell", "odor"),
        "灵敏": ("sensitive", "acute"),
        "敏锐": ("sensitive", "acute"),
        "电瓶车": ("ebike", "e-bike", "electric", "bicycle"),
        "电动车": ("ebike", "e-bike", "electric", "bicycle"),
        "电动自行车": ("ebike", "e-bike", "electric", "bicycle"),
        "自行车": ("bicycle", "bike", "cyclist", "cycling"),
        "单车": ("bicycle", "bike", "cyclist", "cycling"),
        "速度": ("speed",),
        "更快": ("faster", "speed"),
        "快": ("faster", "speed"),
    }
    for term, aliases in cn_aliases.items():
        if term in text:
            tokens.add(term)
            tokens.update(aliases)
    if "cnn" in tokens:
        tokens.update({"convolutional", "neural", "network"})
    if "rnn" in tokens:
        tokens.update({"recurrent", "neural", "network"})
    return tokens


def search_sources(query: str, limit: int = 4) -> list[SourceItem]:
    query_tokens = tokenize(query)
    scored: list[tuple[int, SourceItem]] = []
    for item in SOURCES:
        keyword_hits = len(query_tokens.intersection(item.keywords))
        text_hits = len(query_tokens.intersection(tokenize(item.title + " " + item.snippet)))
        score = keyword_hits * 3 + text_hits + item.authority
        if score > item.authority:
            scored.append((score, item))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored[:limit]]


def all_sources() -> Iterable[SourceItem]:
    return SOURCES
