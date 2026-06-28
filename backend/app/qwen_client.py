from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx


DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen-plus"


def is_qwen_enabled() -> bool:
    return bool(get_config("QWEN_API_KEY"))


def chat_json(system_prompt: str, user_prompt: str, timeout_seconds: float = 12.0) -> Any | None:
    api_key = get_config("QWEN_API_KEY")
    if not api_key:
        return None

    base_url = get_config("QWEN_BASE_URL") or DEFAULT_BASE_URL
    model = get_config("QWEN_MODEL") or DEFAULT_MODEL
    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.post(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
    except Exception:
        return None

    return parse_json_content(content)


def parse_json_content(content: str) -> Any | None:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None
        try:
            return json.loads(content[start : end + 1])
        except json.JSONDecodeError:
            return None


def get_config(name: str) -> str:
    env_value = os.getenv(name, "").strip()
    if env_value:
        return env_value
    return read_dotenv().get(name, "")


def read_dotenv() -> dict[str, str]:
    values: dict[str, str] = {}
    for path in candidate_env_files():
        if not path.exists():
            continue
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.lstrip("\ufeff").strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def candidate_env_files() -> list[Path]:
    current = Path(__file__).resolve()
    backend_dir = current.parents[1]
    project_dir = current.parents[2]
    return [backend_dir / ".env", project_dir / ".env"]
