"""Remotive remote job API."""
from __future__ import annotations

from typing import Any

from ..utils import age_days, clean
from .base import get_session, make_job, title_matches

URL = "https://remotive.com/api/remote-jobs?category=software-dev&limit=500"


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    try:
        r = session.get(URL, timeout=timeout)
        if r.status_code != 200:
            log(f"    remotive -> HTTP {r.status_code}")
            return []
        postings = r.json().get("jobs", [])
    except Exception as exc:  # noqa: BLE001
        log(f"    remotive -> {type(exc).__name__}: {exc}")
        return []

    jobs: list[dict[str, Any]] = []
    for p in postings:
        title = p.get("title", "")
        if not title_matches(title):
            continue
        age = age_days(str(p.get("publication_date", ""))[:10])
        if age is not None and age > max_age:
            continue
        jobs.append(
            make_job(
                source="remotive",
                company=p.get("company_name", ""),
                title=title,
                location=p.get("candidate_required_location", ""),
                url=p.get("url", ""),
                posted_date=p.get("publication_date", ""),
                description=p.get("description", ""),
                salary=p.get("salary", ""),
                employment_type=p.get("job_type", ""),
                remote=True,
            )
        )
    log(f"    remotive -> {len(postings)} listed, {len(jobs)} relevant")
    return jobs
