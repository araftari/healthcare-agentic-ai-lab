"""Input classification and aggregate release policy for this research lab."""

from dataclasses import dataclass
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from io import StringIO
import json
import os

from .core import aggregate, load, load_stays, verify
from .model import strict_json

POLICY_VERSION = "edlab-governance-v2"
DEMO_VERSION = "MIMIC-IV-ED-demo-2.2"
DEMO_CSV_SHA256 = "42d912546ef8f514df020f554000ab3e14788ef369d088334dee21cb51be50b7"
DEMO_GZIP_SHA256 = "fc185cb111a70e9dfd8457c6e1da4f9366dee729e072282995dcd7045a5a3c52"
SYNTHETIC_VERSION = "synthetic-smoke-v1"
PUBLIC_RELEASE_MIN_GROUP = 10
MAX_ARTIFACT_BYTES = 1_000_000
QUERY_VERSION = "ed-disposition-median-v1"


@dataclass(frozen=True)
class DataPolicy:
    dataset: str
    classification: str

    @property
    def model_allowed(self):
        return self.classification in {"synthetic", "verified_public_demo"}

    def metadata(self):
        return {
            "policy_version": POLICY_VERSION,
            "classification": self.classification,
            "model_command_allowed": self.model_allowed,
            "purpose": "retrospective_ed_throughput",
            "handling": "local_working_artifact",
        }


def bounded_read(path):
    with path.open("rb") as stream:
        return stream.read(MAX_ARTIFACT_BYTES + 1)


def approved_demo_snapshot(path):
    """Only allow the versioned, known public bytes into a model-enabled profile."""
    raw = bounded_read(path)
    checksum = sha256(raw).hexdigest()
    if checksum == DEMO_GZIP_SHA256:
        return gzip.decompress(raw)
    if checksum == DEMO_CSV_SHA256:
        return raw
    return None


def classify(path, version):
    if path is None:
        return DataPolicy(SYNTHETIC_VERSION, "synthetic"), None
    demo = approved_demo_snapshot(path) if version == DEMO_VERSION else None
    if demo is not None:
        return DataPolicy(DEMO_VERSION, "verified_public_demo"), demo
    return DataPolicy(version, "restricted_local"), None


def ingest(path, snapshot):
    if snapshot is None:
        return load(path)
    # Use the exact bytes that passed classification, rather than reopening the input.
    return load_stays(StringIO(snapshot.decode("utf-8-sig"), newline=""))


def local_artifact(path):
    raw = bounded_read(path)
    if len(raw) > MAX_ARTIFACT_BYTES:
        raise ValueError("Review records must be at most 1 MB.")
    try:
        data = strict_json(raw)
    except (ValueError, RecursionError):
        raise ValueError("Expected a valid JSON review record.") from None
    if type(data) is not dict:
        raise ValueError("Expected a JSON object for the review record.")
    return data, sha256(raw).hexdigest()


def release_aggregate(policy, stays, report_path, decision_path, privacy_review_ref):
    """Recompute and release only the narrowly approved public-demo fields."""
    if policy.classification != "verified_public_demo":
        raise ValueError("Aggregate release requires the verified public PhysioNet demo.")
    if not privacy_review_ref or not privacy_review_ref.strip():
        raise ValueError("Record an organizational privacy review reference before release.")
    report, report_digest = local_artifact(report_path)
    decision, decision_digest = local_artifact(decision_path)
    if (
        decision.get("report_sha256") != report_digest
        or decision.get("decision") != "approve"
        or decision.get("workflow_state") != "pending_human_review"
        or decision.get("dataset") != policy.dataset
        or type(decision.get("reviewer_ref")) is not str
        or not decision["reviewer_ref"].strip()
    ):
        raise ValueError("A matching analyst approval with a reviewer reference is required.")
    if (
        report.get("state") != "pending_human_review"
        or report.get("dataset") != policy.dataset
        or report.get("governance") != policy.metadata()
        or report.get("query_version") != QUERY_VERSION
        or "cohort_disposition" not in report
        or report["cohort_disposition"] is not None
        or "cohort" not in decision
        or decision["cohort"] is not None
    ):
        raise ValueError("Use an approved current-policy review of all dispositions from the verified demo.")

    evidence = aggregate(stays)
    if (
        not evidence
        or report.get("evidence") != evidence
        or not verify(report.get("claims"), evidence)
    ):
        raise ValueError("Reviewed claims do not match the recomputed demo evidence.")

    rows = [{"disposition": label, **values} for label, values in evidence.items()
            if values["n"] >= PUBLIC_RELEASE_MIN_GROUP]
    if not rows:
        raise ValueError("No groups meet the minimum public release size.")
    released = {
        "artifact": "reviewed_demo_aggregate",
        "dataset": policy.dataset,
        "purpose": "retrospective_ed_throughput",
        "query_version": QUERY_VERSION,
        "policy_version": POLICY_VERSION,
        "minimum_group_size": PUBLIC_RELEASE_MIN_GROUP,
        "rows": rows,
    }

    serialized = json.dumps(released, indent=2, allow_nan=False) + "\n"
    audit = {
        "event": "aggregate_release_prepared",
        "event_time_utc": datetime.now(timezone.utc).isoformat(),
        "policy_version": POLICY_VERSION,
        "dataset": policy.dataset,
        "query_version": QUERY_VERSION,
        "report_sha256": report_digest,
        "decision_sha256": decision_digest,
        "release_sha256": sha256(serialized.encode("utf-8")).hexdigest(),
        "reviewer_ref": decision["reviewer_ref"],
        "privacy_review_ref": privacy_review_ref.strip(),
    }
    return serialized, audit


def write_release_audit(path, audit):
    # An exclusive create prevents accidental replacement of a prior decision record.
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                   "w", encoding="utf-8", newline="\n") as stream:
        json.dump(audit, stream, indent=2, allow_nan=False)
        stream.write("\n")
