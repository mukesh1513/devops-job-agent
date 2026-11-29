"""Job search agent: collect, filter, dedupe, and persist jobs."""
from __future__ import annotations

import datetime as _dt
from typing import Any

from ..db import DB
from ..sources import collect
from ..sources.base import is_us_only, looks_india_or_remote, title_matches
from ..utils import age_days, clean

EXCLUDE_LOCATION_HINTS = [
    "united states",
    "usa only",
    "us only",
    "canada only",
    "must be located in the us",
    "security clearance",
]


def run(
    db: DB,
    config: dict[str, Any],
    profile: dict[str, Any],
    days: int | None = None,
    only: list[str] | None = None,
    log=print,
) -> dict[str, Any]:
    max_age = int(days if days is not None else config.get("max_age_days", 21))
    target_titles = [t.lower() for t in (profile.get("target_titles") or config.get("target_titles") or [])]
    exclude_titles = [t.lower() for t in config.get("exclude_titles", [])]

    log(f"Searching sources (max age {max_age} days)...")
    raw = collect(config, only=only, log=log)

    kept: list[dict[str, Any]] = []
    skipped_title = skipped_age = skipped_location = 0
    seen: set[str] = set()

    for job in raw:
        title_low = clean(job.get("title", "")).lower()
        if not title_low:
            continue
        if any(x in title_low for x in exclude_titles):
            skipped_title += 1
            continue

        # Must look like a target role. Broad hints catch "Software Engineer,
        # Infrastructure" while target_titles catch the primary roles.
        if not title_matches(title_low) and not any(t in title_low for t in target_titles):
            skipped_title += 1
            continue

        age = age_days(job.get("posted_date", ""))
        if age is not None and age > max_age:
            skipped_age += 1
            continue

        location = clean(job.get("location", ""))
        if is_us_only(location) or any(x in location.lower() for x in EXCLUDE_LOCATION_HINTS):
            skipped_location += 1
            continue
        if not looks_india_or_remote(location):
            skipped_location += 1
            continue

        fp = job["fingerprint"]
        if fp in seen:
            continue
        seen.add(fp)
        kept.append(job)

    kept.sort(key=lambda j: (j.get("posted_date") or "", j.get("company") or ""), reverse=True)

    before = db.conn.execute("SELECT COUNT(*) AS n FROM jobs").fetchone()["n"]
    for job in kept:
        db.upsert_job(job)
    after = db.conn.execute("SELECT COUNT(*) AS n FROM jobs").fetchone()["n"]

    # Full searches also clean up rows that no longer pass the location rules
    # (for example, a US-only remote role stored before a filter fix). Applied
    # jobs are never touched, so tracking history stays intact.
    deactivated = 0
    if only is None:
        for job in db.list_jobs(include_inactive=True, limit=None):
            if not job.get("is_active"):
                continue
            if job.get("status") in ("applied", "interview", "offer"):
                continue
            location = clean(job.get("location", ""))
            if (
                is_us_only(location)
                or any(x in location.lower() for x in EXCLUDE_LOCATION_HINTS)
                or not looks_india_or_remote(location)
            ):
                db.set_active(job["id"], False)
                deactivated += 1

    active_total = db.conn.execute(
        "SELECT COUNT(*) AS n FROM jobs WHERE is_active = 1"
    ).fetchone()["n"]

    summary = {
        "raw": len(raw),
        "kept": len(kept),
        "new": after - before,
        "total_in_db": active_total,
        "deactivated": deactivated,
        "skipped_title": skipped_title,
        "skipped_age": skipped_age,
        "skipped_location": skipped_location,
        "searched_at": _dt.datetime.now().isoformat(timespec="seconds"),
    }

    log("")
    if deactivated:
        log(f"Deactivated {deactivated} ineligible stale job(s).")
    log(f"Collected {summary['raw']} raw postings")
    log(f"Kept {summary['kept']} relevant postings ({summary['new']} new in DB)")
    log(
        f"Skipped: {summary['skipped_title']} title, "
        f"{summary['skipped_age']} age, {summary['skipped_location']} location"
    )
    return summary
