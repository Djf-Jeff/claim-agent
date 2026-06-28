from __future__ import annotations

from pathlib import Path


SUPPORTED_TEXT_SUFFIXES = {".txt", ".md", ".csv", ".json", ".log", ".tsv"}


def extract_text_from_upload(filename: str, content: bytes, content_type: str = "") -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in SUPPORTED_TEXT_SUFFIXES or content_type.startswith("text/"):
        return decode_text(content)
    if suffix == ".pdf":
        raise ValueError("PDF extraction is not enabled yet. Please paste text or upload a text/Markdown file.")
    if suffix in {".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx"}:
        raise ValueError("Office document extraction is not enabled yet. Please export or paste the text first.")
    raise ValueError("Unsupported file type. Please upload txt, md, csv, json, log, or tsv files.")


def decode_text(content: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = content.decode("utf-8", errors="ignore")
    return text.replace("\x00", "").strip()
