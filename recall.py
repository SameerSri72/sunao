"""Ask again days later, only about what the reader missed or mixed up.

The server keeps nothing: the questions and their due dates live in the reader's own browser,
because our free host wipes its files on every restart.
"""
from decide import decide
from languages import LANGUAGES
from sarvam import check_answer, write_questions

MAX_ITEMS = 4  # more than this in one go feels like an exam


def pick_items(page: dict, graded: dict) -> list[dict]:
    """Choose what is worth asking again: mistakes first, then what was left out."""
    items = [
        {"source": c["source"], "focus": c["source"], "said": c["text"], "lines": {c["line_no"]}}
        for c in graded["claims"]
        if c["verdict"] == "contradicted"
    ]
    for wanted in ("mixed_up", "missed"):
        items += [
            {"source": r["source"], "focus": r["text"], "said": "", "lines": set(r["line_nos"])}
            for r in graded["results"]
            if r["verdict"] == wanted
        ]
    chosen, used = [], set()
    for item in items:
        if not item["lines"] & used:  # one question per line is enough
            used |= item.pop("lines")
            chosen.append(item)
    return chosen[:MAX_ITEMS]


def make_questions(page: dict, graded: dict) -> list[dict]:
    items = pick_items(page, graded)
    return write_questions(items, LANGUAGES[page["language"]]["english"]) if items else []


def grade_answer(question: str, answer: str, source: str, reply: str, language: str) -> dict:
    """Judge a spoken answer and choose what Sunao replies."""
    phrases = LANGUAGES[language]
    verdict = decide(check_answer(question, answer, source, reply))
    feedback = phrases["right"] if verdict == "right" else f"{phrases['reminder']} {source}"
    return {"verdict": verdict, "feedback": feedback}
