"""Checks for decide.py. Run: python check_decide.py"""
from decide import decide

CASES = [
    # probabilities, threshold, expected
    ({"got_it": 0.90, "missed": 0.06, "mixed_up": 0.04}, 0.6, "got_it"),
    ({"got_it": 0.08, "missed": 0.11, "mixed_up": 0.81}, 0.6, "mixed_up"),
    ({"got_it": 0.40, "missed": 0.25, "mixed_up": 0.35}, 0.6, "not_sure"),
    ({"got_it": 0.20, "missed": 0.60, "mixed_up": 0.20}, 0.6, "missed"),  # exactly on the line
    ({"got_it": 0.20, "missed": 0.70, "mixed_up": 0.10}, 0.9, "not_sure"),  # uses `threshold`
]

if __name__ == "__main__":
    failures = 0
    for probabilities, threshold, expected in CASES:
        actual = decide(probabilities, threshold)
        ok = actual == expected
        failures += not ok
        print("PASS" if ok else "FAIL", probabilities, f"threshold={threshold}",
              f"expected={expected} got={actual}")
    raise SystemExit(f"{failures} failed" if failures else 0)
