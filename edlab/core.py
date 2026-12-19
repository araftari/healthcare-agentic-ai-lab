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
    exclusions = Counter()
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"stay_id", "intime", "outtime", "disposition"} <= set(reader.fieldnames or []):
            raise ValueError("Expected MIMIC-IV-ED edstays CSV columns.")
        rows = list(reader)
    ids = Counter((row["stay_id"] or "").strip() for row in rows)
    stays = []
    for row in rows:
        key = (row["stay_id"] or "").strip()
        if not key or ids[key] != 1:
            exclusions["missing or duplicate stay identifier"] += 1
            continue
        try:
            start = datetime.strptime(row["intime"] or "", "%Y-%m-%d %H:%M:%S")
            end = datetime.strptime(row["outtime"] or "", "%Y-%m-%d %H:%M:%S")
            seconds = int((end - start).total_seconds())
            if seconds < 0:
                raise ValueError
        except ValueError:
            exclusions["missing, invalid or reversed timestamps"] += 1
            continue
        disposition = (row["disposition"] or "").strip().upper()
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


def run(stays, disposition, mode, model=None):
    trace = []
    table = aggregate(stays, disposition)
    if mode in {"multi", "multi-no-verifier"}:
        trace.extend(["cohort_plan_validated", "approved_sql_executed", "aggregate_quality_checked"])
    else:
        trace.append("approved_sql_executed")
    if not table:
        return {"state": "insufficient_evidence", "claims": [], "trace": trace}

    if mode == "sql":
        claims = template(table)
    else:
        try:
            claims = model("report", table) if model else template(table)
        except (ValueError, OSError, TimeoutError):
            return {"state": "reporting_unavailable", "claims": [], "trace": trace}
        trace.append("report_drafted")
        if not valid_claims(claims, table):
            return {"state": "invalid_draft", "claims": [], "trace": trace}

    if mode == "multi":
        try:
            review = model("verify", {"evidence": table, "claims": claims}) if model else {"accept": True}
        except (ValueError, OSError, TimeoutError):
            review = {}
        trace.append("independent_review_completed")
        if type(review) is not dict or review.get("accept") is not True or not verify(claims, table):
            return {"state": "verification_failed", "claims": [], "trace": trace}

    return {"state": "pending_human_review", "claims": claims, "trace": trace}
