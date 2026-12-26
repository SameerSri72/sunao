"""Sunao web app. Run: uvicorn app:app --reload   then open http://localhost:8000"""
import base64
import json
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sarvamai.core.api_error import ApiError

from decide import decide
from hello import TEXT as QUESTION
from hello import speak
from sarvam import check_points, transcribe

ROOT = Path(__file__).parent
MAX_AUDIO_BYTES = 5_000_000

load_dotenv(ROOT / ".env")
PAGE = json.loads((ROOT / "data" / "idgah.json").read_text(encoding="utf-8"))
app = FastAPI(title="Sunao")


@app.exception_handler(ApiError)
def sarvam_failed(request: Request, error: ApiError) -> JSONResponse:
    print(f"Sarvam error {error.status_code}: {error.body}")
    return JSONResponse({"detail": "Sarvam could not answer. Please try again."}, status_code=502)


def feedback_text(results: list[dict]) -> str:
    """A short, kind reply. It quotes the book's own line, never a rewritten one."""
    mixed_up = [r for r in results if r["verdict"] == "mixed_up"]
    if mixed_up:
        return f"बहुत अच्छा सुनाया! बस एक बात फिर से देखो। किताब में लिखा है: {mixed_up[0]['source']}"
    if any(r["verdict"] == "got_it" for r in results):
        return "वाह, बहुत अच्छा सुनाया!"
    return "थोड़ा और बताओ, फिर क्या हुआ?"


@app.get("/")
def home() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/page")
def get_page() -> dict:
    return {key: PAGE[key] for key in ("title", "author", "lines")}


@app.get("/api/question")
def get_question() -> FileResponse:
    return FileResponse(speak(QUESTION), media_type="audio/wav")


@app.post("/api/retell")
def retell(audio: UploadFile) -> dict:
    """Voice in, checked key points out. Plain `def`, so slow calls run in a worker thread."""
    data = audio.file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Recording is too long.")
    # Browsers send e.g. "audio/webm;codecs=opus"; keep only the part before ";"
    content_type = (audio.content_type or "audio/webm").split(";")[0]
    transcript = transcribe(data, content_type, PAGE["keyterms"]).strip()
    if not transcript:
        raise HTTPException(422, "I could not hear anything. Please try again.")

    results = []
    for point, probabilities in zip(PAGE["key_points"], check_points(PAGE, transcript), strict=True):
        results.append({
            "text": point["text"],
            "line_nos": point["line_nos"],
            "source": " ".join(PAGE["lines"][n - 1] for n in point["line_nos"]),
            "verdict": decide(probabilities),
            "probabilities": probabilities,
        })
    feedback = feedback_text(results)
    return {
        "transcript": transcript,
        "results": results,
        "feedback": feedback,
        "feedback_audio": base64.b64encode(speak(feedback).read_bytes()).decode(),
    }
