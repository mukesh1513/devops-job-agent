"""Jooble API (free key; requires JOOBLE_API_KEY)."""
from __future__ import annotations

import os
from typing import Any

from ..utils import age_days
from .base import get_session, make_job, title_matches


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    key = os.environ.get("JOOBLE_API_KEY", "")
    if not key:
        log("    jooble -> skipped (set JOOBLE_API_KEY)")
        return []

    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    jobs: list[dict[str, Any]] = []
    queries = ["devops engineer", "azure devops", "site reliability engineer", "platform engineer"]

    for query in queries:
        try:
            r = session.post(
                f"https://jooble.org/api/{key}",
                json={"keywords": query, "location": "India", "page": "1"},
                timeout=timeout,
            )
            if r.status_code != 200:
                log(f"    jooble:{query} -> HTTP {r.status_code}")
                continue
            postings = r.json().get("jobs", [])
        except Exception as exc:  # noqa: BLE001
            log(f"    jooble:{query} -> {type(exc).__name__}: {exc}")
            continue

        kept = 0
        for p in postings:
            title = p.get("title", "")
            if not title_matches(title):
                continue
            posted = p.get("updated", "")
            age = age_days(str(posted)[:10])
            if age is not None and age > max_age:
                continue
            jobs.append(
                make_job(
                    source="jooble",
                    company=p.get("company") or p.get("source") or "Unknown",
                    title=title,
                    location=p.get("location", ""),
                    url=p.get("link", ""),
                    posted_date=posted,
                    description=p.get("snippet", ""),
                    salary=p.get("salary", ""),
                )
            )
            kept += 1
        log(f"    jooble:{query} -> {len(postings)} listed, {kept} relevant")

    return jobs
