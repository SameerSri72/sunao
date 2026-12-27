"""Pages a reader can retell: the built-in sample, and ones made from their own text."""
import hashlib
import json
import re
from pathlib import Path

from languages import LANGUAGES
from sarvam import CACHE, SunaoError, write_key_points

SAMPLE_ID = "idgah"
SAMPLE = json.loads((Path(__file__).parent / "data" / "idgah.json").read_text(encoding="utf-8"))
MAX_CHARACTERS = 4000


def split_lines(text: str) -> list[str]:
    """Split page text into sentences. These numbered lines are the proof we show."""
    parts = re.split(r"(?<=[।॥?!.])\s+|\n+", text)
    return [part.strip() for part in parts if re.search(r"\w", part)]


def make_page(text: str, language: str) -> tuple[str, dict]:
    """Create a page from text and save it. The same text always gets the same id."""
    text = text.strip()
    if len(text) > MAX_CHARACTERS:
        raise SunaoError(f"Please keep it to one page (up to {MAX_CHARACTERS} characters).")
    lines = split_lines(text)
    if len(lines) < 3:
        raise SunaoError("Please add at least three sentences.")
    page = {
        "language": language,
        "title": lines[0][:40],
        "author": "",
        "keyterms": [],
        "lines": lines,
        "key_points": write_key_points(lines, LANGUAGES[language]["english"]),
    }
    page_id = hashlib.sha256(f"{language}|{text}".encode()).hexdigest()[:16]
    CACHE.mkdir(exist_ok=True)
    (CACHE / f"page_{page_id}.json").write_text(json.dumps(page, ensure_ascii=False), encoding="utf-8")
    return page_id, page


def load_page(page_id: str) -> dict | None:
    if page_id == SAMPLE_ID:
        return SAMPLE
    if not re.fullmatch(r"[0-9a-f]{16}", page_id):  # never build a file path from odd input
        return None
    path = CACHE / f"page_{page_id}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
