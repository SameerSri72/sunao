"""Turn a retelling into verdicts and one kind sentence. Used by the app and by the accuracy test."""
from concurrent.futures import ThreadPoolExecutor

from decide import decide
from languages import LANGUAGES
from sarvam import check_claims, check_points

CLAIM_THRESHOLD = 0.75  # stricter than for key points: this is where we tell readers they are wrong


def grade(page: dict, transcript: str) -> dict:
    """Check the key points and everything the reader said, then choose what Sunao replies."""
    with ThreadPoolExecutor() as pool:  # the two checks do not need each other, so run both at once
        points_job = pool.submit(check_points, page, transcript)
        claims_job = pool.submit(check_claims, page, transcript)
        point_probabilities, raw_claims = points_job.result(), claims_job.result()

    results = [
        {
            "text": point["text"],
            "line_nos": point["line_nos"],
            "source": " ".join(page["lines"][n - 1] for n in point["line_nos"]),
            "verdict": decide(probabilities),
            "probabilities": probabilities,
        }
        for point, probabilities in zip(page["key_points"], point_probabilities, strict=True)
    ]
    claims = [
        {
            **claim,
            "source": page["lines"][claim["line_no"] - 1],
            "verdict": decide(claim["probabilities"], CLAIM_THRESHOLD),
        }
        for claim in raw_claims
    ]
    if claims and all(claim["verdict"] in {"supported", "not_on_page"} for claim in claims):
        # Everything the reader said is clearly fine, so do not accuse them of a mix-up
        for result in results:
            if result["verdict"] == "mixed_up":
                result["verdict"] = "not_sure"
    return {"results": results, "claims": claims, "feedback": feedback_text(results, claims, page["language"])}


def feedback_text(results: list[dict], claims: list[dict], language: str) -> str:
    """A short, kind reply. It quotes the book's own line, never a rewritten one."""
    phrases = LANGUAGES[language]
    mistakes = [r for r in results + claims if r["verdict"] in {"mixed_up", "contradicted"}]
    if mistakes:  # mention only the one we are surest about
        surest = max(mistakes, key=lambda r: r["probabilities"][r["verdict"]])
        return f"{phrases['mixed_up']} {surest['source']}"
    if any(r["verdict"] in {"got_it", "supported"} for r in results + claims):
        return phrases["praise"]
    return phrases["more"]
