"""Jobicy remote job API (industry=devops)."""
from __future__ import annotations

from typing import Any

from ..utils import age_days
from .base import get_session, make_job, title_matches

URL = "https://jobicy.com/api/v2/remote-jobs?count=50&industry=devops"


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    try:
        r = session.get(URL, timeout=timeout)
        if r.status_code != 200:
            log(f"    jobicy -> HTTP {r.status_code}")
            return []
        data = r.json()
        postings = data.get("jobs", [])
    except Exception as exc:  # noqa: BLE001
        log(f"    jobicy -> {type(exc).__name__}: {exc}")
        return []

    jobs: list[dict[str, Any]] = []
    for p in postings:
        title = p.get("jobTitle", "")
        if not title_matches(title):
            continue
        age = age_days(str(p.get("pubDate", ""))[:10])
        if age is not None and age > max_age:
            continue
        geo = p.get("jobGeo", "")
        jobs.append(
            make_job(
                source="jobicy",
                company=p.get("companyName", ""),
                title=title,
                location=geo,
                url=p.get("url", ""),
                posted_date=p.get("pubDate", ""),
                description=p.get("jobDescription") or p.get("jobExcerpt", ""),
                salary=p.get("annualSalaryMin", ""),
                employment_type=", ".join(p.get("jobType", []) or []),
                remote=True,
            )
        )
    log(f"    jobicy -> {len(postings)} listed, {len(jobs)} relevant")
    return jobs
