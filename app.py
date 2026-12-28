"""Sunao web app. Run: uvicorn app:app --reload   then open http://localhost:8000"""
import base64
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from sarvamai.core.api_error import ApiError

from grading import grade
from languages import LANGUAGES
from pages import SAMPLE_ID, load_page, make_page
from recall import grade_answer, make_questions
from sarvam import SunaoError, read_photo, speak, transcribe

ROOT = Path(__file__).parent
MAX_UPLOAD_BYTES = 5_000_000
VISITOR_LIMIT = 60  # requests that spend credits, per visitor per day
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


def hear(audio: UploadFile, language: str, keyterms: list[str]) -> str:
    # Browsers send e.g. "audio/webm;codecs=opus"; keep only the part before ";"
    content_type = (audio.content_type or "audio/webm").split(";")[0]
    transcript = transcribe(read_upload(audio), content_type, language, keyterms).strip()
    if not transcript:
        raise HTTPException(422, "I could not hear anything. Please try again.")
    return transcript


def with_voice(reply: dict, language: str) -> dict:
    """Add the spoken version of `feedback`, as text the browser can play."""
    voice = speak(reply["feedback"], language).read_bytes()
    return {**reply, "feedback_audio": base64.b64encode(voice).decode()}


def find_page(page_id: str) -> dict:
    page = load_page(page_id)
    if page is None:
        raise HTTPException(404, "I no longer have that page. Please add it again.")
    return page


def public_page(page_id: str, page: dict) -> dict:
    return {"id": page_id, **{k: page[k] for k in ("title", "author", "language", "lines")}}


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
    """Voice in, checked retelling out. Plain `def`, so slow calls run in a worker thread."""
    page = find_page(page_id)
    transcript = hear(audio, page["language"], page["keyterms"])
    return with_voice({"transcript": transcript, **grade(page, transcript)}, page["language"])


class Retelling(BaseModel):
    page_id: str
    transcript: str = Field(max_length=2000)


@app.post("/api/recall/questions", dependencies=[Depends(limit_usage)])
def recall_questions(retelling: Retelling) -> list[dict]:
    """Questions for another day. Called after the feedback, so the reader never waits for it."""
    page = find_page(retelling.page_id)
    return make_questions(page, grade(page, retelling.transcript))  # grading again is free: it is cached


class SpokenQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    language: str


@app.post("/api/recall/ask", dependencies=[Depends(limit_usage)])
def recall_ask(spoken: SpokenQuestion) -> FileResponse:
    language = known_language(spoken.language)
    return FileResponse(speak(spoken.question, language), media_type="audio/wav")


@app.post("/api/recall/answer", dependencies=[Depends(limit_usage)])
def recall_answer(
    audio: UploadFile,
    language: Language,
    question: Annotated[str, Form(max_length=300)],
    answer: Annotated[str, Form(max_length=500)],
    source: Annotated[str, Form(max_length=1500)],
) -> dict:
    transcript = hear(audio, language, [])
    graded = grade_answer(question, answer, source, transcript, language)
    return with_voice({"transcript": transcript, **graded}, language)
