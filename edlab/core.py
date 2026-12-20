"""Offline ED throughput analysis and bounded reporting workflows."""

import csv
import gzip
import math
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter

from .model import ModelFailure

TABLE = "CREATE TABLE stays (disposition TEXT, seconds INTEGER)"
QUERY = """
WITH ranked AS (
    SELECT disposition, seconds,
           ROW_NUMBER() OVER (PARTITION BY disposition ORDER BY seconds) AS position,
           COUNT(*) OVER (PARTITION BY disposition) AS total
    FROM stays
    WHERE (? IS NULL OR disposition = ?)
)
SELECT disposition, MAX(total),
       AVG(CASE WHEN position IN ((total + 1) / 2, (total + 2) / 2)
                THEN seconds END)
FROM ranked GROUP BY disposition ORDER BY disposition
"""
DISPOSITIONS = {
    "ADMITTED", "HOME", "ELOPED", "EXPIRED", "LEFT WITHOUT BEING SEEN",
    "LEFT AGAINST MEDICAL ADVICE", "TRANSFER", "OTHER", "UNKNOWN",
}
MIN_GROUP = 5


@dataclass(frozen=True)
class Stay:
    disposition: str
    seconds: int


def load(path: Path):
    """Read only the four source fields used by the analysis."""
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        return load_stays(stream)


def load_stays(stream):
    exclusions = Counter()
    reader = csv.DictReader(stream)
    source_fields = ("stay_id", "intime", "outtime", "disposition")
    if not set(source_fields) <= set(reader.fieldnames or []):
        raise ValueError("Expected MIMIC-IV-ED edstays CSV columns.")
    rows = [tuple(row[field] for field in source_fields) for row in reader]
    ids = Counter((stay_id or "").strip() for stay_id, *_ in rows)
    stays = []
    for stay_id, intime, outtime, recorded_disposition in rows:
        key = (stay_id or "").strip()
        if not key or ids[key] != 1:
            exclusions["missing or duplicate stay identifier"] += 1
            continue
        try:
            start = datetime.strptime(intime or "", "%Y-%m-%d %H:%M:%S")
            end = datetime.strptime(outtime or "", "%Y-%m-%d %H:%M:%S")
            seconds = int((end - start).total_seconds())
            if seconds < 0:
                raise ValueError
        except ValueError:
            exclusions["missing, invalid or reversed timestamps"] += 1
            continue
        disposition = (recorded_disposition or "").strip().upper()
        stays.append(Stay(disposition if disposition in DISPOSITIONS else "UNKNOWN", seconds))
    return stays, dict(exclusions)


def aggregate(stays, disposition=None):
    with sqlite3.connect(":memory:") as db:
        db.execute(TABLE)
        db.executemany("INSERT INTO stays VALUES (?, ?)",
                       ((stay.disposition, stay.seconds) for stay in stays))
        db.execute("PRAGMA query_only = ON")
        rows = db.execute(QUERY, (disposition, disposition)).fetchall()
    return evidence(rows)


def evidence(rows):
    return {
        label: {"n": count, "median_minutes": round(seconds / 60, 2)}
        for label, count, seconds in rows if count >= MIN_GROUP
    }


def reference(stays, disposition=None):
    """Independent implementation for benchmark reconciliation."""
    groups = defaultdict(list)
    for stay in stays:
        if disposition is None or stay.disposition == disposition:
            groups[stay.disposition].append(stay.seconds)
    return evidence((label, len(values), median(values)) for label, values in groups.items())


def template(table):
    return [{"disposition": label, **values} for label, values in table.items()]


def valid_claims(claims, table):
    if not isinstance(claims, list) or len(claims) > len(table):
        return False
    return all(
        type(item) is dict
        and set(item) == {"disposition", "n", "median_minutes"}
        and type(item["disposition"]) is str
        and item["disposition"] in table
        and type(item["n"]) is int
        and 0 <= item["n"] <= 1_000_000_000
        and type(item["median_minutes"]) in {int, float}
        and 0 <= item["median_minutes"] <= 1_000_000_000
        and math.isfinite(item["median_minutes"])
        for item in claims
    )


def verify(claims, table):
    return valid_claims(claims, table) and (
        sorted(claims, key=lambda item: item["disposition"]) == template(table)
    )


def claim_findings(claims, table):
    if not valid_claims(claims, table):
        return ["invalid_claim_schema_or_unsupported_group"]
    labels = Counter(item["disposition"] for item in claims)
    findings = []
    if set(table) - labels.keys():
        findings.append("missing_group")
    if any(count > 1 for count in labels.values()):
        findings.append("duplicate_group")
    for field in ("n", "median_minutes"):
        if any(item[field] != table[item["disposition"]][field] for item in claims):
            findings.append(f"incorrect_{field}")
    return findings


def call_agent(model, role, payload):
    start = perf_counter()
    error = None
    result = None
    try:
        result = model(role, payload)
    except ModelFailure as exc:
        error = str(exc)
    except TimeoutError:
        error = "model_timeout"
    except (ValueError, OSError):
        error = "model_execution_failed"
    return result, {
        "role": role,
        "outcome": error or "model_response_received",
        "latency_ms": round((perf_counter() - start) * 1000, 3),
    }


def review_draft(claims, table, model=None):
    findings = claim_findings(claims, table)
    if model is None:
        return findings, None
    review, diagnostic = call_agent(model, "verify", {"evidence": table, "claims": claims})
    if diagnostic["outcome"] == "model_response_received":
        if type(review) is not dict or set(review) != {"accept"} or type(review["accept"]) is not bool:
            diagnostic["outcome"] = "invalid_verifier_response"
        else:
            diagnostic["outcome"] = "model_accepted" if review["accept"] else "model_rejected"
    return findings, diagnostic


def run(stays, disposition, mode, model=None, *, benchmark_only=False):
    table = aggregate(stays, disposition)
    result = {
        "state": "insufficient_evidence",
        "claims": [],
        "trace": ["approved_sql_executed"],
        "evidence": table,
        "findings": [],
        "agent_diagnostics": [],
    }
    if not table:
        return result

    claims = template(table)
    if mode != "sql":
        if model is not None:
            claims, diagnostic = call_agent(model, "report", table)
            result["agent_diagnostics"].append(diagnostic)
            if diagnostic["outcome"] != "model_response_received":
                result["state"] = "reporting_unavailable"
                return result
        result["trace"].append("report_drafted")
        result["findings"] = claim_findings(claims, table)
        if not valid_claims(claims, table):
            result["state"] = "invalid_draft"
            return result

    if mode == "multi":
        findings, diagnostic = review_draft(claims, table, model)
        result["findings"] = findings
        result["trace"].append("claims_compared_with_evidence")
        if diagnostic:
            result["agent_diagnostics"].append(diagnostic)
            result["trace"].append("model_verification_attempted")
        if findings or (diagnostic and diagnostic["outcome"] != "model_accepted"):
            result["state"] = "verification_failed"
            return result

    if not benchmark_only and result["findings"]:
        result["trace"].append("claims_compared_with_evidence")
        result["state"] = "verification_failed"
        return result

    result["claims"] = claims
    result["state"] = "pending_human_review"
    return result
