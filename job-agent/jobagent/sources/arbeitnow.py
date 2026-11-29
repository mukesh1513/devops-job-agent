"""Arbeitnow job board API (Europe-heavy, useful for remote roles)."""
from __future__ import annotations

from typing import Any

from ..utils import age_days
from .base import get_session, make_job, title_matches

URL = "https://www.arbeitnow.com/api/job-board-api?page={page}"


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    jobs: list[dict[str, Any]] = []
    total = 0

    for page in (1, 2):
        try:
            r = session.get(URL.format(page=page), timeout=timeout)
            if r.status_code != 200:
                log(f"    arbeitnow -> HTTP {r.status_code}")
                break
            postings = r.json().get("data", [])
        except Exception as exc:  # noqa: BLE001
            log(f"    arbeitnow -> {type(exc).__name__}: {exc}")
            break

        total += len(postings)
        for p in postings:
            title = p.get("title", "")
            if not title_matches(title):
                continue
            posted = p.get("created_at") or ""
            age = age_days(str(posted)[:10])
            if age is not None and age > max_age:
                continue
            jobs.append(
                make_job(
                    source="arbeitnow",
                    company=p.get("company_name", ""),
                    title=title,
                    location=p.get("location", ""),
                    url=p.get("url", ""),
                    posted_date=posted,
                    description=p.get("description", ""),
                    employment_type=", ".join(p.get("job_types", []) or []),
                    remote=bool(p.get("remote")),
                )
            )

    log(f"    arbeitnow -> {total} listed, {len(jobs)} relevant")
    return jobs
