"""Himalayas remote job board API."""
from __future__ import annotations

from typing import Any

from ..utils import age_days, clean
from .base import get_session, make_job, title_matches

URL = "https://himalayas.app/jobs/api?limit=100&offset={offset}"


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    jobs: list[dict[str, Any]] = []
    total = 0

    for page in range(3):
        try:
            r = session.get(URL.format(offset=page * 100), timeout=timeout)
            if r.status_code != 200:
                log(f"    himalayas -> HTTP {r.status_code}")
                break
            data = r.json()
            postings = data.get("jobs", [])
        except Exception as exc:  # noqa: BLE001
            log(f"    himalayas -> {type(exc).__name__}: {exc}")
            break

        total += len(postings)
        if not postings:
            break

        for p in postings:
            title = p.get("title", "")
            if not title_matches(title):
                continue
            posted = p.get("pubDate") or p.get("publishedAt") or ""
            age = age_days(str(posted)[:10])
            if age is not None and age > max_age:
                continue
            restrictions = p.get("locationRestrictions") or []
            location = ", ".join(clean(x) for x in restrictions) or "Remote"
            jobs.append(
                make_job(
                    source="himalayas",
                    company=p.get("companyName", ""),
                    title=title,
                    location=location,
                    url=p.get("applicationLink") or p.get("guid") or "",
                    posted_date=posted,
                    description=p.get("description") or p.get("excerpt", ""),
                    employment_type=p.get("employmentType", ""),
                    remote=True,
                )
            )
        if not data.get("nextCursor"):
            break

    log(f"    himalayas -> {total} listed, {len(jobs)} relevant")
    return jobs
