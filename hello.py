"""Smallest possible check that your API key works: Bulbul asks Sunao's question."""
from pathlib import Path

from dotenv import load_dotenv

from languages import LANGUAGES
from sarvam import speak

if __name__ == "__main__":
    load_dotenv(Path(__file__).parent / ".env")
    print(f"Saved: {speak(LANGUAGES['hi-IN']['question'])}")
