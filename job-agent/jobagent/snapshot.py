"""Public snapshot of real jobs for the hosted dashboard.

GitHub Actions runners start with an empty database and several job boards
block their IP range. A committed snapshot gives the public dashboard a stable
baseline of real postings even when a daily run can only reach a few sources.

Only public job fields are exported. Descriptions, resumes, contact details,
and local paths are never included.
"""
from __future__ import annotations

import datetime as _dt
from typing import TYPE_CHECKING, Any

from .utils import DATA_DIR, load_json, save_json

if TYPE_CHECKING:  # avoid a runtime import cycle
    from .db import DB

SEED_FILE = DATA_DIR / "jobs_seed.json"

PUBLIC_FIELDS = (
    "id",
    "fingerprint",
    "source",
    "company",
    "title",
    "location",
    "url",
    "posted_date",
    "score",
    "score_reasons",
    "missing_skills",
    "salary",
    "employment_type",
    "remote",
)


def export_jobs(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for job in jobs:
        row = {key: job.get(key) for key in PUBLIC_FIELDS}
        row["remote"] = bool(job.get("remote"))
        rows.append(row)
    return rows


def write_seed(jobs: list[dict[str, Any]]) -> str:
    save_json(
        SEED_FILE,
        {
            "version": 1,
            "snapshot_at": _dt.date.today().isoformat(),
            "jobs": export_jobs(jobs),
        },
    )
    return str(SEED_FILE)


def load_seed() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    data = load_json(SEED_FILE, {}) or {}
    if not isinstance(data, dict):
        return [], {}
    jobs = data.get("jobs")
    meta = {
        "snapshot_at": data.get("snapshot_at", ""),
        "count": len(jobs) if isinstance(jobs, list) else 0,
    }
    return (jobs if isinstance(jobs, list) else []), meta


def find_job(fingerprint: str) -> dict[str, Any] | None:
    """Look up a baseline job by its stable fingerprint."""
    jobs, _ = load_seed()
    for job in jobs:
        if job.get("fingerprint") == fingerprint:
            return job
    return None


def import_seed(db: "DB") -> int:
    """Load the committed baseline into a fresh CI database.

    Import happens after matching so the seed's real scores are preserved.
    Freshly collected jobs always win when a fingerprint already exists.
    """
    jobs, _ = load_seed()
    imported = 0

    for job in jobs:
        fingerprint = job.get("fingerprint") or ""
        if not fingerprint:
            continue
        existing = db.get_job_by_fingerprint(fingerprint)
        if existing:
            continue
        job_id = db.upsert_job(job)
        db.update_score(
            job_id,
            int(job.get("score") or 0),
            job.get("score_reasons") or [],
            job.get("missing_skills") or [],
        )
        imported += 1

    return imported
