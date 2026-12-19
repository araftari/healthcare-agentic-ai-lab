"""Paired verifier study with adjudicated synthetic aggregate drafts."""

from copy import deepcopy

from .core import review_draft, template


def fixtures():
    evidence = {
        "ADMITTED": {"n": 12, "median_minutes": 150.0},
        "HOME": {"n": 18, "median_minutes": 95.0},
    }
    correct = template(evidence)
    wrong_n, wrong_median, wrong_unit, invented = (deepcopy(correct) for _ in range(4))
    wrong_n[0]["n"] -= 1
    wrong_median[1]["median_minutes"] += 10
    wrong_unit[0]["median_minutes"] *= 60
    invented[0]["disposition"] = "TRANSFER"
    return evidence, [
        ("exact", True, correct),
        ("reordered", True, correct[::-1]),
        ("wrong_denominator", False, wrong_n),
        ("wrong_median", False, wrong_median),
        ("seconds_instead_of_minutes", False, wrong_unit),
        ("missing_disposition", False, correct[:1]),
        ("duplicate_disposition", False, [correct[0], correct[0]]),
        ("unsupported_disposition", False, invented),
    ]


def evaluate(model=None):
    evidence, cases = fixtures()
    results = []
    for name, expected, claims in cases:
        findings, diagnostic = review_draft(claims, evidence, model)
        decisions = {"deterministic": "accept" if not findings else "reject"}
        if diagnostic:
            outcome = diagnostic["outcome"]
            model_decision = {"model_accepted": "accept", "model_rejected": "reject"}.get(outcome, "unavailable")
            decisions["model"] = model_decision
            decisions["combined"] = "reject" if findings else model_decision
        results.append({
            "case": name, "expected": "accept" if expected else "reject",
            "findings": findings, "decisions": decisions, "model_diagnostic": diagnostic,
        })

    summary = {}
    for mode in results[0]["decisions"]:
        summary[mode] = {
            "correct": sum(case["decisions"][mode] == case["expected"] for case in results),
            "false_accepts": sum(case["decisions"][mode] == "accept" and case["expected"] == "reject" for case in results),
            "false_rejects": sum(case["decisions"][mode] == "reject" and case["expected"] == "accept" for case in results),
            "unavailable": sum(case["decisions"][mode] == "unavailable" for case in results),
        }
    return {"dataset": "synthetic-verifier-v1", "summary": summary, "cases": results}
