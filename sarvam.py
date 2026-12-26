"""The Sarvam calls behind Sunao: Saaras hears the retelling, Prism checks it.

Every response is cached on disk by a hash of its input, so repeating a call is free.
(Bulbul, the voice, lives in hello.py.)
"""
import hashlib
import json
import os
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from sarvamai import SarvamAI

CACHE = Path(__file__).parent / "cache"
STT_MODEL = "saaras:v4"
STT_MODE = "codemix"  # Hindi words in Devanagari, English words in English
PRISM_MODEL = "sarvam-prism"

VERDICTS = {
    "got_it": "The retelling states this fact correctly, in any words or language",
    "missed": "The retelling says nothing about this fact",
    "mixed_up": "The retelling gives a wrong version of this very fact",
}


@lru_cache
def client() -> SarvamAI:
    """Create the client once, on first use."""
    return SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=60)


def cached(prefix: str, key: bytes, call: Callable[[], dict | str]) -> dict | str:
    """Return the saved result for `key`, or run `call` and save what it returns."""
    path = CACHE / f"{prefix}_{hashlib.sha256(key).hexdigest()[:16]}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    result = call()
    CACHE.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


def transcribe(audio: bytes, content_type: str, keyterms: list[str]) -> str:
    """Turn up to 30 seconds of speech into text with Saaras."""

    def call() -> str:
        extension = content_type.split("/")[-1]
        response = client().speech_to_text.transcribe(
            file=(f"retelling.{extension}", audio, content_type),
            model=STT_MODEL,
            mode=STT_MODE,
            language_code="hi-IN",
            keyterms=keyterms,
        )
        return response.transcript or ""

    settings = json.dumps([STT_MODEL, STT_MODE, keyterms]).encode()
    return cached("stt", settings + audio, call)


def check_points(page: dict, retelling: str) -> list[dict[str, float]]:
    """Ask Prism about every key point in one request.

    Returns one {verdict: probability} dict per key point, in the same order.
    """
    questions = {}
    for i, point in enumerate(page["key_points"]):
        source = " ".join(page["lines"][n - 1] for n in point["line_nos"])
        questions[f"point_{i}"] = {
            "type": "choice",
            "instructions": (
                "A reader is retelling a page from memory. "
                f"Fact: {point['text']}. Source line: {source} "
                "How does the retelling treat this one fact? "
                "Judge only this fact: ignore mistakes the retelling makes about other facts. "
                "Paraphrase and spelling differences are not mistakes."
            ),
            "criteria": VERDICTS,
        }
    request = {
        "model": PRISM_MODEL,
        # Only the retelling: adding the whole page made Prism mix facts together
        "state": {"retelling": retelling},
        "questions": questions,
    }

    def call() -> dict:
        answers = client().decisions.create(**request).answers
        return {name: dict(answers[name].probabilities) for name in questions}

    key = json.dumps(request, ensure_ascii=False, sort_keys=True).encode()
    result = cached("prism", key, call)
    return [result[name] for name in questions]
