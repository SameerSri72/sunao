"""First Sarvam call: Bulbul asks the question at the heart of Sunao.

Responses are cached on disk, so running this twice costs credits only once.
"""
import base64
import hashlib
import os
from pathlib import Path

from dotenv import load_dotenv
from sarvamai import SarvamAI

ROOT = Path(__file__).parent
TEXT = "अच्छा, फिर क्या हुआ?"
MODEL = "bulbul:v4-flash"
SPEAKER = "ishita_hi_ads"


def speak(text: str) -> Path:
    """Return a WAV file of `text`, calling Bulbul only if it is not cached."""
    key = hashlib.sha256(f"{MODEL}|{SPEAKER}|{text}".encode()).hexdigest()[:16]
    path = ROOT / "cache" / f"tts_{key}.wav"
    if path.exists():
        print("Using cached audio")
        return path

    client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])
    response = client.text_to_speech.convert(
        text=text, language_code="hi-IN", model=MODEL, speaker=SPEAKER
    )
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(base64.b64decode("".join(response.audios)))
    return path


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    print(f"Saved: {speak(TEXT)}")
