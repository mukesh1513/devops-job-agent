"""Persistent application tracking shared by the CLI and the static dashboard.

The public dashboard is rebuilt from a fresh SQLite database on every GitHub
Action run, so status updates cannot live only in ``data/jobs.db``. This module
stores a small, public-safe tracking file keyed by the job fingerprint:

    data/tracking.json

It deliberately contains no phone number, email, resume path, or free-text
notes. Only company, title, URL, score, and application status are published.
"""
from __future__ import annotations

import datetime as _dt
from typing import TYPE_CHECKING, Any

from .utils import DATA_DIR, load_json, save_json

if TYPE_CHECKING:  # avoid a runtime import cycle
    from .db import DB

TRACKING_FILE = DATA_DIR / "tracking.json"
APPLIED_STATUSES = ("applied", "interview", "offer")
STATUS_RANK = {
    "new": 0,
    "shortlisted": 1,
    "applied": 2,
    "interview": 3,
    "offer": 4,
    "rejected": 5,
    "skipped": 5,
}


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def load() -> dict[str, dict[str, Any]]:
    data = load_json(TRACKING_FILE, {}) or {}
    if not isinstance(data, dict):
        return {}
    apps = data.get("applications", data)
    if not isinstance(apps, dict):
        return {}
    return {str(key): value for key, value in apps.items() if isinstance(value, dict)}


def save(apps: dict[str, dict[str, Any]]) -> None:
    save_json(
        TRACKING_FILE,
        {
            "version": 1,
            "updated_at": _now(),
            "applications": apps,
        },
    )


def record(job: dict[str, Any], status: str, **fields: Any) -> None:
    """Upsert one application status, keyed by the stable job fingerprint."""
    fingerprint = job.get("fingerprint") or ""
    if not fingerprint or status not in STATUS_RANK:
        return

    apps = load()
    entry = apps.get(fingerprint, {})
    entry.update(
        {
            "company": job.get("company", ""),
            "title": job.get("title", ""),
            "url": job.get("url", ""),
            "location": job.get("location", ""),
            "source": job.get("source", ""),
            "posted_date": job.get("posted_date", ""),
            "score": int(job.get("score") or 0),
            "status": status,
            "updated_at": _now(),
        }
    )
    if fields.get("applied_at"):
        entry["applied_at"] = fields["applied_at"]
    if fields.get("follow_up_at"):
        entry["follow_up_at"] = fields["follow_up_at"]
    if "has_pack" in fields:
        # A generated pack does not disappear when the status changes later.
        entry["has_pack"] = bool(entry.get("has_pack")) or bool(fields["has_pack"])

    apps[fingerprint] = entry
    save(apps)


def sync_from_db(jobs: list[dict[str, Any]]) -> int:
    """Write local SQLite statuses into tracking.json.

    Only jobs that have been shortlisted, applied to, or given a pack are
    recorded. Plain "new" jobs stay out of the file because the committed
    baseline already contains them.
    """
    apps = load()
    changed = 0

    for job in jobs:
        fingerprint = job.get("fingerprint") or ""
        if not fingerprint:
            continue
        status = job.get("status") or "new"
        has_pack = bool(job.get("pack_path"))
        if status == "new" and not has_pack:
            continue

        entry = apps.get(fingerprint, {})
        entry.update(
            {
                "company": job.get("company", ""),
                "title": job.get("title", ""),
                "url": job.get("url", ""),
                "location": job.get("location", ""),
                "source": job.get("source", ""),
                "posted_date": job.get("posted_date", ""),
                "score": int(job.get("score") or 0),
                "status": status,
                "updated_at": _now(),
                "has_pack": has_pack,
            }
        )
        if job.get("applied_at"):
            entry["applied_at"] = job["applied_at"]
        if job.get("follow_up_at"):
            entry["follow_up_at"] = job["follow_up_at"]
        apps[fingerprint] = entry
        changed += 1

    if changed:
        save(apps)
    return changed


def apply_to_db(db: "DB") -> int:
    """Pull tracking statuses into the local database before tailoring.

    Without this, a role marked applied on the hosted dashboard could be
    selected for tailoring again because the fresh CI database has no status
    for it. Tracking wins only when it is at least as new as the database row,
    so an older public status cannot overwrite a newer local update.
    """
    apps = load()
    changed = 0

    for fingerprint, entry in apps.items():
        status = entry.get("status") or ""
        if status not in STATUS_RANK:
            continue
        job = db.get_job_by_fingerprint(fingerprint)
        if not job:
            continue
        current = job.get("status") or "new"
        if current == status:
            continue

        tracking_updated = str(entry.get("updated_at") or "")
        db_updated = str(job.get("status_updated_at") or "")
        if current != "new" and tracking_updated and db_updated and tracking_updated < db_updated:
            continue

        fields: dict[str, Any] = {}
        if entry.get("applied_at"):
            fields["applied_at"] = entry["applied_at"]
        if entry.get("follow_up_at"):
            fields["follow_up_at"] = entry["follow_up_at"]
        db.set_status(job["id"], status, **fields)
        changed += 1

    return changed


def apply_to_jobs(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Overlay tracking statuses and append applications that aged out."""
    apps = load()
    seen: set[str] = set()

    for job in jobs:
        fingerprint = job.get("fingerprint") or ""
        seen.add(fingerprint)
        entry = apps.get(fingerprint)
        if not entry:
            continue
        if entry.get("status"):
            job["status"] = entry["status"]
        if entry.get("applied_at"):
            job["applied_at"] = entry["applied_at"]
        if entry.get("follow_up_at"):
            job["follow_up_at"] = entry["follow_up_at"]
        if entry.get("has_pack"):
            job["has_pack"] = True

    for fingerprint, entry in apps.items():
        if fingerprint in seen:
            continue
        if entry.get("status") not in APPLIED_STATUSES + ("shortlisted", "rejected", "skipped"):
            continue
        jobs.append(
            {
                "id": None,
                "fingerprint": fingerprint,
                "company": entry.get("company", ""),
                "title": entry.get("title", ""),
                "location": entry.get("location", ""),
                "url": entry.get("url", ""),
                "source": entry.get("source", ""),
                "posted_date": entry.get("posted_date", ""),
                "score": int(entry.get("score") or 0),
                "status": entry.get("status") or "new",
                "reasons": [],
                "missing": [],
                "salary": "",
                "employment_type": "",
                "has_pack": bool(entry.get("has_pack")),
                "applied_at": entry.get("applied_at", ""),
                "follow_up_at": entry.get("follow_up_at", ""),
                "tracked_only": True,
            }
        )
    return jobs
