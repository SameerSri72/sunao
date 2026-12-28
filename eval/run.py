"""Accuracy test with planted mistakes. Run from the project folder: python -m eval.run [--voice]

Prompts and thresholds may be tuned only on the "tune" stories. Report the "test" stories.
--voice speaks every retelling with Bulbul and transcribes it with Saaras first.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

from grading import grade
from languages import LANGUAGES
from sarvam import LLM_MODEL, RETRY, cached, client, speak, transcribe, write_key_points

FOLDER = Path(__file__).parent
BASELINE_PROMPT = """A reader retold a book page from memory. Compare the retelling with the numbered lines.
List every statement in the retelling that conflicts with the page. Things left out are not mistakes.
Paraphrase, another language and spelling differences are not mistakes.
Most retellings have no mistakes. If there are none, use an empty list.
Reply with JSON only, no markdown: {"mistakes": [{"reader_said": "...", "page_says": "...", "line_no": 1}]}"""


def heard(retelling: str) -> str:
    language = "hi-IN" if re.search(r"[\u0900-\u097f]", retelling) else "en-IN"
    return transcribe(speak(retelling, language).read_bytes(), "audio/wav", "hi-IN", [])


def baseline(page: dict, retelling: str) -> list[int]:
    """One plain question to 105B. Returns the line numbers it says were contradicted."""
    numbered = "\n".join(f"{n}. {line}" for n, line in enumerate(page["lines"], start=1))
    messages = [
        {"role": "system", "content": BASELINE_PROMPT},
        {"role": "user", "content": f"Page:\n{numbered}\n\nRetelling:\n{retelling}"},
    ]

    def call() -> str:
        return client().chat.completions(
            model=LLM_MODEL, messages=messages, reasoning_effort=None, temperature=0, max_tokens=800,
            request_options=RETRY,
        ).choices[0].message.content or ""

    reply = cached("baseline", json.dumps(messages, ensure_ascii=False).encode(), call)
    return [int(n) for n in re.findall(r'"line_no":\s*(\d+)', reply)]


def run_case(job: tuple[dict, dict, bool]) -> dict:
    page, case, voice = job
    retelling = heard(case["retelling"]) if voice else case["retelling"]
    graded = grade(page, retelling)
    accused = [c["line_no"] for c in graded["claims"] if c["verdict"] == "contradicted"]
    accused += [n for r in graded["results"] if r["verdict"] == "mixed_up" for n in r["line_nos"]]
    row = {
        "story": page["story"], "split": page["split"], "kind": case["kind"], "retelling": retelling,
        "accused": sorted(set(accused)), "baseline": baseline(page, retelling),
        "proof": case.get("proof", []), "feedback": graded["feedback"],
        "claims": [(c["text"], c["verdict"], c["line_no"], round(max(c["probabilities"].values()), 2))
                   for c in graded["claims"]],
        "points": [(r["text"], r["verdict"], r["line_nos"], round(max(r["probabilities"].values()), 2))
                   for r in graded["results"]],
    }
    row["right_quote"] = any(page["lines"][n - 1] in graded["feedback"] for n in row["proof"])
    if case["kind"] == "partial":
        left_out = [r for r in graded["results"] if not set(r["line_nos"]) & set(case["covers"])]
        row["left_out"] = len(left_out)
        row["left_out_found"] = sum(r["verdict"] == "missed" for r in left_out)
    return row


def summary(rows: list[dict]) -> dict[str, str]:
    mistakes = [r for r in rows if r["kind"] == "mistake"]
    fine = [r for r in rows if r["kind"] != "mistake"]
    partial = [r for r in rows if r["kind"] == "partial"]
    return {
        "Planted mistakes caught": f"{sum(bool(r['accused']) for r in mistakes)}/{len(mistakes)}",
        "  and the right line read out": f"{sum(r['right_quote'] for r in mistakes)}/{len(mistakes)}",
        "False alarms on retellings with no mistake": f"{sum(bool(r['accused']) for r in fine)}/{len(fine)}",
        "Left-out key points found": f"{sum(r['left_out_found'] for r in partial)}/{sum(r['left_out'] for r in partial)}",
        "105B alone: mistakes caught": f"{sum(bool(r['baseline']) for r in mistakes)}/{len(mistakes)}",
        "105B alone: right line": f"{sum(bool(set(r['baseline']) & set(r['proof'])) for r in mistakes)}/{len(mistakes)}",
        "105B alone: false alarms": f"{sum(bool(r['baseline']) for r in fine)}/{len(fine)}",
    }


def main() -> None:
    load_dotenv(FOLDER.parent / ".env")
    voice = "--voice" in sys.argv
    pages = json.loads((FOLDER / "cases.json").read_text(encoding="utf-8"))["pages"]
    for page in pages:
        page["language"] = "hi-IN"
        page["key_points"] = write_key_points(page["lines"], LANGUAGES["hi-IN"]["english"])
    jobs = [(page, case, voice) for page in pages for case in page["cases"]]
    with ThreadPoolExecutor(max_workers=3) as pool:  # more than this hits Sarvam's rate limit
        rows = list(pool.map(run_case, jobs))
    name = "results_voice.json" if voice else "results_typed.json"
    (FOLDER / name).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    for split in ("tune", "test"):
        print(f"\n{split.upper()} stories ({'voice' if voice else 'typed'})")
        for label, value in summary([r for r in rows if r["split"] == split]).items():
            print(f"  {label:<45}{value}")


if __name__ == "__main__":
    main()
