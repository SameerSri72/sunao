"""Sunao web app. Run: uvicorn app:app --reload   then open http://localhost:8000"""
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sarvamai.core.api_error import ApiError

from decide import decide
from languages import LANGUAGES
from pages import SAMPLE_ID, load_page, make_page
from sarvam import SunaoError, check_claims, check_points, read_photo, speak, transcribe

ROOT = Path(__file__).parent
MAX_UPLOAD_BYTES = 5_000_000
VISITOR_LIMIT = 60  # requests that spend credits, per visitor per day
CLAIM_THRESHOLD = 0.75  # stricter than for key points: this is where we tell readers they are wrong
TOTAL_LIMIT = 400  # and for everybody together

load_dotenv(ROOT / ".env")
app = FastAPI(title="Sunao")
usage: Counter[tuple[date, str]] = Counter()


@app.exception_handler(ApiError)
def sarvam_failed(request: Request, error: ApiError) -> JSONResponse:
    print(f"Sarvam error {error.status_code}: {error.body}")
    return JSONResponse({"detail": "Sarvam could not answer. Please try again."}, status_code=502)


@app.exception_handler(SunaoError)
def cannot_continue(request: Request, error: SunaoError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=422)


def limit_usage(request: Request) -> None:
    """Protect our credits on the public link."""
    forwarded = request.headers.get("x-forwarded-for")  # set by the host's proxy
    visitor = forwarded.split(",")[0].strip() if forwarded else request.client.host
    today = date.today()
    if usage[today, visitor] >= VISITOR_LIMIT or usage[today, "everyone"] >= TOTAL_LIMIT:
        raise HTTPException(429, "Sunao has listened a lot today. Please come back tomorrow.")
    usage[today, visitor] += 1
    usage[today, "everyone"] += 1


def known_language(language: Annotated[str, Form()]) -> str:
    if language not in LANGUAGES:
        raise HTTPException(422, "Unknown language.")
    return language


Language = Annotated[str, Depends(known_language)]


def read_upload(upload: UploadFile) -> bytes:
    data = upload.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "That file is too large.")
    return data


def find_page(page_id: str) -> dict:
    page = load_page(page_id)
    if page is None:
        raise HTTPException(404, "I no longer have that page. Please add it again.")
    return page


def public_page(page_id: str, page: dict) -> dict:
    return {"id": page_id, **{k: page[k] for k in ("title", "author", "language", "lines")}}


def feedback_text(results: list[dict], claims: list[dict], language: str) -> str:
    """A short, kind reply. It quotes the book's own line, never a rewritten one."""
    phrases = LANGUAGES[language]
    wrong = [c for c in claims if c["verdict"] == "contradicted"]
    if wrong:  # claims point at one exact line, so quote those first
        surest = max(wrong, key=lambda c: c["probabilities"]["contradicted"])
        return f"{phrases['mixed_up']} {surest['source']}"
    mixed_up = [r for r in results if r["verdict"] == "mixed_up"]
    if mixed_up:
        return f"{phrases['mixed_up']} {mixed_up[0]['source']}"
    if any(r["verdict"] in {"got_it", "supported"} for r in results + claims):
        return phrases["praise"]
    return phrases["more"]


@app.get("/")
def home() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/languages")
def get_languages() -> dict:
    return {code: language["name"] for code, language in LANGUAGES.items()}


@app.get("/api/sample")
def get_sample() -> dict:
    return public_page(SAMPLE_ID, find_page(SAMPLE_ID))


@app.get("/api/question/{page_id}")
def get_question(page_id: str) -> FileResponse:
    language = find_page(page_id)["language"]
    return FileResponse(speak(LANGUAGES[language]["question"], language), media_type="audio/wav")


@app.post("/api/photo", dependencies=[Depends(limit_usage)])
def photo(image: UploadFile, language: Language) -> dict:
    """Photo in, text out. The reader can fix the text before using it."""
    data = read_upload(image)
    if not data.startswith(b"\xff\xd8"):
        raise HTTPException(422, "Please send a JPEG photo.")
    text = read_photo(data, language)
    if not text.strip():
        raise HTTPException(422, "I could not find any text. Try a flatter, brighter photo.")
    return {"text": text}


@app.post("/api/pages", dependencies=[Depends(limit_usage)])
def add_page(text: Annotated[str, Form()], language: Language) -> dict:
    return public_page(*make_page(text, language))


@app.post("/api/retell", dependencies=[Depends(limit_usage)])
def retell(audio: UploadFile, page_id: Annotated[str, Form()]) -> dict:
    """Voice in, checked key points out. Plain `def`, so slow calls run in a worker thread."""
    page = find_page(page_id)
    language = page["language"]
    # Browsers send e.g. "audio/webm;codecs=opus"; keep only the part before ";"
    content_type = (audio.content_type or "audio/webm").split(";")[0]
    transcript = transcribe(read_upload(audio), content_type, language, page["keyterms"]).strip()
    if not transcript:
        raise HTTPException(422, "I could not hear anything. Please try again.")

    with ThreadPoolExecutor() as pool:  # the two checks do not need each other, so run both at once
        points_job = pool.submit(check_points, page, transcript)
        claims_job = pool.submit(check_claims, page, transcript)
        point_probabilities, claims = points_job.result(), claims_job.result()

    results = []
    for point, probabilities in zip(page["key_points"], point_probabilities, strict=True):
        results.append({
            "text": point["text"],
            "line_nos": point["line_nos"],
            "source": " ".join(page["lines"][n - 1] for n in point["line_nos"]),
            "verdict": decide(probabilities),
            "probabilities": probabilities,
        })
    claims = [
        {
            **claim,
            "source": page["lines"][claim["line_no"] - 1],
            "verdict": decide(claim["probabilities"], CLAIM_THRESHOLD),
        }
        for claim in claims
    ]
    if claims and all(claim["verdict"] in {"supported", "not_on_page"} for claim in claims):
        # Everything the reader said is clearly fine, so do not accuse them of a mix-up
        for result in results:
            if result["verdict"] == "mixed_up":
                result["verdict"] = "not_sure"
    feedback = feedback_text(results, claims, language)
    return {
        "transcript": transcript,
        "results": results,
        "claims": claims,
        "feedback": feedback,
        "feedback_audio": base64.b64encode(speak(feedback, language).read_bytes()).decode(),
    }
