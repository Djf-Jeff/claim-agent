import json
import queue
import threading

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from .feedback_store import save_feedback
from .file_extractor import extract_text_from_upload
from .models import FeedbackRequest, VerifyRequest, VerifyResponse
from .pipeline import run_verification


app = FastAPI(
    title="ClaimLens API",
    description="A multi-source claim verification and evidence organization demo.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/verify", response_model=VerifyResponse)
def verify(payload: VerifyRequest) -> VerifyResponse:
    return run_verification(payload.text, payload.retrieval_mode, str(payload.source_url) if payload.source_url else None)


@app.post("/api/feedback")
def feedback(payload: FeedbackRequest) -> dict[str, str]:
    save_feedback(payload)
    return {"status": "saved"}


@app.post("/api/extract-file")
async def extract_file(file: UploadFile = File(...)) -> dict[str, str | int]:
    content = await file.read()
    if len(content) > 2_000_000:
        return {"status": "error", "message": "File is too large. Please upload a file under 2MB.", "text": ""}
    try:
        text = extract_text_from_upload(file.filename or "upload", content, file.content_type or "")
    except ValueError as exc:
        return {"status": "error", "message": str(exc), "text": ""}
    return {"status": "ok", "message": "File extracted.", "text": text[:100_000], "characters": len(text)}


@app.post("/api/verify/stream")
def verify_stream(payload: VerifyRequest) -> StreamingResponse:
    events: queue.Queue[dict[str, object] | None] = queue.Queue()

    def worker() -> None:
        try:
            result = run_verification(
                payload.text,
                payload.retrieval_mode,
                str(payload.source_url) if payload.source_url else None,
                on_step=lambda step: events.put({"type": "step", "payload": step.model_dump(mode="json")}),
            )
            events.put({"type": "result", "payload": result.model_dump(mode="json")})
        except Exception as exc:
            events.put({"type": "error", "payload": {"message": str(exc)}})
        finally:
            events.put(None)

    threading.Thread(target=worker, daemon=True).start()
    return StreamingResponse(stream_events(events), media_type="text/event-stream")


def stream_events(events: queue.Queue[dict[str, object] | None]):
    while True:
        event = events.get()
        if event is None:
            break
        yield f"event: {event['type']}\n"
        yield f"data: {json.dumps(event['payload'], ensure_ascii=False)}\n\n"
