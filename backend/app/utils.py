from __future__ import annotations

from hashlib import md5


def stable_id(prefix: str, text: str) -> str:
    return f"{prefix}_{md5(text.encode('utf-8')).hexdigest()[:8]}"


def freshness_score(published_at: str) -> int:
    try:
        year = int(published_at[:4])
    except ValueError:
        return 3
    if year >= 2024:
        return 5
    if year >= 2022:
        return 4
    if year >= 2020:
        return 3
    return 2
