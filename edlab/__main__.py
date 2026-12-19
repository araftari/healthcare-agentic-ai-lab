"""Run an ED review or compare reporting approaches."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from .core import DISPOSITIONS, load, reference, run, verify, Stay
from .model import local_command
from .verifier import evaluate

MODES = ("sql", "single", "multi", "multi-no-verifier")


def synthetic():
    return [
        Stay(label, seconds)
        for label, values in (
            ("ADMITTED", [3600, 7200, 9000, 10800, 14400, 18000]),
            ("HOME", [1800, 2400, 3600, 5400, 7200]),
            ("ELOPED", [600]),
        )
        for seconds in values
    ]


def benchmark(stays, model, trials):
    entries = {}
    cases = [(choice, reference(stays, choice)) for choice in [None, *sorted(DISPOSITIONS)]]
    for mode in MODES:
        times = []
        outcomes = Counter()
        case_results = []
        matched = rejected = unsupported = escalated_with_evidence = 0
        for trial in range(1, trials + 1):
            for choice, expected in cases:
                start = perf_counter()
                report = run(stays, choice, mode, model)
                times.append((perf_counter() - start) * 1000)
                state = report["state"]
                outcomes.update([state])
                case_results.append({
                    "trial": trial, "disposition": choice, "state": state,
                    "latency_ms": round(times[-1], 3), "findings": report["findings"],
                    "agent_diagnostics": report["agent_diagnostics"],
                })
                if state == "pending_human_review":
                    correct = bool(expected) and verify(report["claims"], expected)
                    matched += correct
                    unsupported += not correct
                else:
                    rejected += state == "verification_failed"
                    escalated_with_evidence += bool(expected)
                    matched += state == "insufficient_evidence" and not expected
        entries[mode] = {
            "cases": len(times),
            "outcomes": dict(outcomes),
            "case_results": case_results,
            "matched_reference_or_expected_abstention": matched,
            "drafts_with_unsupported_or_missing_claims": unsupported,
            "verification_rejections": rejected,
            "escalations_with_reference_evidence": escalated_with_evidence,
            "median_latency_ms": round(median(times), 3),
        }
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("review", "benchmark", "verify-benchmark"))
    source = parser.add_mutually_exclusive_group(required=False)
    source.add_argument("--synthetic", action="store_true")
    source.add_argument("--csv", type=Path)
    parser.add_argument("--dataset-version")
    parser.add_argument("--mode", choices=MODES, default="multi")
    parser.add_argument("--disposition", choices=sorted(DISPOSITIONS))
    parser.add_argument("--model-command", help="Trusted local executable with the JSON stdin/stdout contract")
    parser.add_argument("--model-label", help="Model identifier recorded with the results")
    parser.add_argument("--trials", type=int, default=1)
    args = parser.parse_args()
    if args.action == "verify-benchmark":
        if args.csv or args.synthetic or args.disposition:
            parser.error("verify-benchmark uses its own synthetic fixtures")
        try:
            output = evaluate(local_command(args.model_command) if args.model_command else None)
        except (OSError, ValueError) as err:
            parser.exit(1, f"Unable to initialize verifier: {err}\n")
        output["model_label"] = args.model_label
        print(json.dumps(output, indent=2, allow_nan=False))
        return
    if not (args.csv or args.synthetic):
        parser.error("review and benchmark require --csv or --synthetic")
    if args.csv and not args.dataset_version:
        parser.error("--csv requires --dataset-version")
    if args.trials < 1:
        parser.error("--trials must be positive")
    if args.action == "benchmark" and args.disposition:
        parser.error("--disposition is only supported for review")
    try:
        model = local_command(args.model_command) if args.model_command else None
        stays, exclusions = (synthetic(), {}) if args.synthetic else load(args.csv)
    except (OSError, ValueError) as err:
        parser.exit(1, f"Unable to initialize workflow: {err}\n")
    output = {
        "dataset": "synthetic-smoke-v1" if args.synthetic else args.dataset_version,
        "model_label": args.model_label,
        "reporting_backend": "external-local-command" if model else "deterministic-replay",
    }
    if args.action == "benchmark":
        output["results"] = benchmark(stays, model, args.trials)
    else:
        output.update({
            "mode": args.mode,
            "cohort_disposition": args.disposition,
            "excluded_rows": exclusions,
            **run(stays, args.disposition, args.mode, model),
        })
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
