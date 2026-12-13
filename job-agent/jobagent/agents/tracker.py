"""Application tracker CLI helpers."""
from __future__ import annotations

import datetime as _dt
from typing import Any

from .. import snapshot, tracking
from ..db import DB, STATUSES


def list_jobs(
    db: DB,
    min_score: int = 0,
    status: str | None = None,
    limit: int = 30,
    search: str | None = None,
) -> list[dict[str, Any]]:
    jobs = db.list_jobs(min_score=min_score, status=status, limit=limit, search=search)
    if not jobs:
        print("No jobs found. Run `python run.py search` and `python run.py match` first.")
        return jobs

    print(f"{'ID':>4}  {'SCORE':>5}  {'STATUS':<11}  {'COMPANY':<24}  {'TITLE':<46}  LOCATION")
    print("-" * 132)
    for job in jobs:
        status_value = job.get("status") or "new"
        print(
            f"{job['id']:>4}  {job['score']:>5}  {status_value:<11}  "
            f"{(job['company'] or '')[:24]:<24}  {(job['title'] or '')[:46]:<46}  "
            f"{(job['location'] or '')[:28]}"
        )
    print(f"\n{len(jobs)} job(s). Use `python run.py tailor --job ID` to generate a pack.")
    return jobs


def mark(
    db: DB,
    status: str,
    job_id: int | None = None,
    fingerprint: str | None = None,
    notes: str = "",
    follow_up_days: int = 7,
) -> None:
    if job_id is not None:
        job = db.get_job(job_id)
    elif fingerprint:
        job = db.get_job_by_fingerprint(fingerprint)
        if not job:
            job = snapshot.find_job(fingerprint)
    else:
        raise SystemExit("Provide a job ID or --fingerprint.")

    if not job:
        target = f"#{job_id}" if job_id is not None else f"fingerprint {fingerprint[:12]}..."
        raise SystemExit(
            f"Job {target} not found in the local database or the committed baseline. "
            "Run `python run.py search` first."
        )
    if status not in STATUSES:
        raise SystemExit(f"Unknown status {status!r}. Use one of: {', '.join(STATUSES)}")

    fields: dict[str, Any] = {"notes": notes} if notes else {}
    if status == "applied":
        fields["applied_at"] = _dt.datetime.now().isoformat(timespec="seconds")
        fields["follow_up_at"] = (_dt.date.today() + _dt.timedelta(days=follow_up_days)).isoformat()

    if job_id is not None or db.get_job_by_fingerprint(job.get("fingerprint", "")):
        in_db = True
        db.set_status(job["id"], status, **fields)
    else:
        in_db = False

    tracking.record(
        job,
        status,
        applied_at=fields.get("applied_at"),
        follow_up_at=fields.get("follow_up_at"),
        has_pack=bool(job.get("pack_path")),
    )

    print(f"#{job.get('id') or 'baseline'} {job['company']} - {job['title']} -> {status}")
    if status == "applied":
        print(f"Follow-up reminder set for {fields['follow_up_at']}.")
    if not in_db:
        print("Baseline-only job: saved to data/tracking.json.")
    print("Tracking updated. Run `python run.py sync` to publish it to the dashboard.")


def stats(db: DB) -> None:
    data = db.stats()
    print("Job pipeline")
    print("=" * 50)
    print(f"  Total jobs collected : {data['total_jobs']}")
    print(f"  Strong matches (70+) : {data['high_matches']}")
    print(f"  Average match score  : {data['avg_score']}")
    print(f"  Applications sent    : {data['applied']}")
    print(f"  Interviews / offers  : {data['interviews']}")
    if data["applied"]:
        rate = round(100 * data["interviews"] / data["applied"], 1)
        print(f"  Interview rate       : {rate}%")
    print("\nStatus breakdown")
    for status, count in data["status_counts"].items():
        print(f"  {status:<11} {count}")

    print("\nTop sources")
    for source, count in db.source_counts()[:10]:
        print(f"  {source:<24} {count}")


def followups(db: DB, days: int = 7) -> None:
    rows = db.followups(within_days=days)
    if not rows:
        print("No follow-ups due. Keep applying.")
        return
    print("Follow-ups due")
    print("-" * 90)
    for row in rows:
        print(
            f"  #{row['id']:<4} {row['company'][:24]:<24} {row['title'][:40]:<40} "
            f"applied {row['applied_at'] or '?'}"
        )
