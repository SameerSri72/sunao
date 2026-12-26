"""Turn Prism's probabilities into one verdict, or admit that we are not sure."""

THRESHOLD = 0.6  # a starting guess, to be tuned on the accuracy test


def decide(probabilities: dict[str, float], threshold: float = THRESHOLD) -> str:
    """Return the most likely verdict, or "not_sure" if it is below `threshold`.

    A reader should never be told they are wrong on weak evidence.
    """
    best = max(probabilities, key=probabilities.get)
    if probabilities[best] >= threshold:
        return best
    return "not_sure"
