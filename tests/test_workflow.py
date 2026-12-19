import tempfile
import unittest
from pathlib import Path

from edlab.__main__ import benchmark, synthetic
from edlab.core import aggregate, load, reference, run, template
from edlab.verifier import evaluate


class WorkflowTests(unittest.TestCase):
    def test_group_medians_and_suppression(self):
        stays = synthetic()
        self.assertEqual(aggregate(stays), {
            "ADMITTED": {"n": 6, "median_minutes": 165.0},
            "HOME": {"n": 5, "median_minutes": 60.0},
        })
        self.assertEqual(aggregate(stays), reference(stays))
        self.assertEqual(run(stays, "ELOPED", "multi")["state"], "insufficient_evidence")

    def test_duplicate_and_invalid_rows(self):
        content = """stay_id,intime,outtime,disposition
1,2020-01-01 01:00:00,2020-01-01 02:00:00,HOME
1,2020-01-01 01:00:00,2020-01-01 02:00:00,HOME
2,2020-01-01 02:00:00,2020-01-01 01:00:00,HOME
3,2020-01-01 01:00:00,2020-01-01 02:00:00,unrecognized
"""
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "stays.csv"
            path.write_text(content)
            stays, exclusions = load(path)
        self.assertEqual(len(stays), 1)
        self.assertEqual(stays[0].disposition, "UNKNOWN")
        self.assertEqual(sum(exclusions.values()), 3)

    def test_verifier_and_ablation(self):
        def reporting_error(role, payload):
            if role == "verify":
                return {"accept": True}
            claims = template(payload)
            claims[0]["median_minutes"] += 100
            return claims

        verified = run(synthetic(), None, "multi", reporting_error)
        self.assertEqual(verified["state"], "verification_failed")
        self.assertEqual(verified["claims"], [])
        results = benchmark(synthetic(), reporting_error, 1)
        self.assertEqual(results["multi"]["drafts_with_unsupported_or_missing_claims"], 0)
        self.assertGreater(results["multi-no-verifier"]["drafts_with_unsupported_or_missing_claims"], 0)

    def test_failed_model_abstains(self):
        def unavailable(role, payload):
            raise TimeoutError

        result = run(synthetic(), None, "single", unavailable)
        self.assertEqual(result["state"], "reporting_unavailable")
        self.assertEqual(result["claims"], [])
        self.assertEqual(result["agent_diagnostics"][0]["outcome"], "model_timeout")

    def test_verifier_tracks_overacceptance_separately(self):
        result = evaluate(lambda role, payload: {"accept": True})
        self.assertEqual(result["summary"]["deterministic"]["correct"], 8)
        self.assertEqual(result["summary"]["model"]["false_accepts"], 6)
        self.assertEqual(result["summary"]["combined"]["correct"], 8)

    def test_malformed_verifier_fails_closed(self):
        def malformed(role, payload):
            return {"accept": "yes"} if role == "verify" else template(payload)

        result = run(synthetic(), None, "multi", malformed)
        self.assertEqual(result["state"], "verification_failed")
        self.assertTrue(result["evidence"])
        self.assertEqual(result["agent_diagnostics"][-1]["outcome"], "invalid_verifier_response")


if __name__ == "__main__":
    unittest.main()
