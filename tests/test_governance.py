from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from edlab.core import run, Stay
from edlab.governance import (
    classify, DataPolicy, DEMO_VERSION, ingest, QUERY_VERSION, release_aggregate,
    write_release_audit,
)


class GovernanceTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.stays = [Stay("HOME", 600)] * 10 + [Stay("TRANSFER", 1200)] * 5
        self.policy = DataPolicy(DEMO_VERSION, "verified_public_demo")
        self.report = self.root / "report.json"
        self.decision = self.root / "decision.json"
        report = {
            **run(self.stays, None, "sql"),
            "dataset": DEMO_VERSION,
            "governance": self.policy.metadata(),
            "query_version": QUERY_VERSION,
            "cohort_disposition": None,
        }
        self.report.write_text(json.dumps(report), encoding="utf-8")
        self.approval = {
            "report_sha256": sha256(self.report.read_bytes()).hexdigest(),
            "decision": "approve",
            "dataset": DEMO_VERSION,
            "workflow_state": "pending_human_review",
            "cohort": None,
            "reviewer_ref": "reviewer-001",
            "reason": "Internal review notes",
        }
        self.save_decision()

    def save_decision(self):
        self.decision.write_text(json.dumps(self.approval), encoding="utf-8")

    def test_label_alone_never_enables_model_execution(self):
        path = self.root / "unverified.csv"
        path.write_text("stay_id,intime,outtime,disposition\n")
        policy, snapshot = classify(path, DEMO_VERSION)
        self.assertFalse(policy.model_allowed)
        self.assertIsNone(snapshot)
        runner_marker = self.root / "invoked"
        runner = self.root / "runner"
        runner.write_text(f"#!/bin/sh\ntouch '{runner_marker}'\n")
        runner.chmod(0o700)
        result = subprocess.run([
            sys.executable, "-m", "edlab", "review", "--csv", str(path),
            "--dataset-version", DEMO_VERSION, "--model-command", str(runner),
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("restricted or unverified", result.stderr)
        self.assertFalse(runner_marker.exists())

    def test_verified_snapshot_does_not_reopen_source(self):
        path = self.root / "demo.csv"
        raw = b"stay_id,intime,outtime,disposition\n1,2020-01-01 01:00:00,2020-01-01 02:00:00,HOME\n"
        path.write_bytes(raw)
        with patch("edlab.governance.DEMO_CSV_SHA256", sha256(raw).hexdigest()):
            policy, snapshot = classify(path, DEMO_VERSION)
        path.unlink()
        self.assertTrue(policy.model_allowed)
        self.assertEqual(ingest(path, snapshot), ([Stay("HOME", 3600)], {}))

    def test_release_minimizes_fields_and_preserves_local_audit(self):
        content, audit = release_aggregate(
            self.policy, self.stays, self.report, self.decision, "privacy-ticket-01",
        )
        artifact = json.loads(content)
        self.assertEqual(artifact["rows"], [{"disposition": "HOME", "n": 10, "median_minutes": 10.0}])
        self.assertNotIn("reviewer-001", content)
        self.assertNotIn("Internal review notes", content)
        self.assertNotIn("privacy-ticket-01", content)
        self.assertEqual(audit["release_sha256"], sha256(content.encode()).hexdigest())
        self.assertEqual(audit["privacy_review_ref"], "privacy-ticket-01")
        path = self.root / "audit.json"
        write_release_audit(path, audit)
        with self.assertRaises(FileExistsError):
            write_release_audit(path, audit)

    def test_release_denies_restricted_and_stale_or_returned_approval(self):
        restricted = DataPolicy(DEMO_VERSION, "restricted_local")
        with self.assertRaisesRegex(ValueError, "verified public"):
            release_aggregate(restricted, self.stays, self.report, self.decision, "ticket-01")
        self.approval["decision"] = "return"
        self.save_decision()
        with self.assertRaisesRegex(ValueError, "matching analyst approval"):
            release_aggregate(self.policy, self.stays, self.report, self.decision, "ticket-01")
        self.approval["decision"] = "approve"
        self.save_decision()
        self.report.write_text(self.report.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "matching analyst approval"):
            release_aggregate(self.policy, self.stays, self.report, self.decision, "ticket-01")
