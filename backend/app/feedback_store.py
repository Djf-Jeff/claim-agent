from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .models import FeedbackRequest


def save_feedback(feedback: FeedbackRequest) -> None:
    path = feedback_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    record = feedback.model_dump(mode="json")
    record["created_at"] = datetime.now(timezone.utc).isoformat()
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def feedback_path() -> Path:
    return Path(__file__).resolve().parent / "data" / "feedback.jsonl"
