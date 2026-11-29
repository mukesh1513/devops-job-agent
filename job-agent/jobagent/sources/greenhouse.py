"""Greenhouse job boards.

List endpoint is light; job detail is fetched only for titles that look relevant,
which keeps a daily run fast even with 20+ boards.
"""
from __future__ import annotations

from typing import Any

from ..utils import age_days, clean
from .base import get_session, make_job, polite_sleep, title_matches

LIST_URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"
DETAIL_URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs/{job_id}"


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    jobs: list[dict[str, Any]] = []

    for board in config.get("greenhouse_boards", []):
        token = board["token"]
        name = board.get("name", token)
        try:
            r = session.get(LIST_URL.format(token=token), timeout=timeout)
            if r.status_code != 200:
                log(f"    greenhouse:{token} -> HTTP {r.status_code}")
                continue
            postings = r.json().get("jobs", [])
        except Exception as exc:  # noqa: BLE001
            log(f"    greenhouse:{token} -> {type(exc).__name__}: {exc}")
            continue

        candidates = []
        for p in postings:
            title = p.get("title", "")
            if not title_matches(title):
                continue
            posted = p.get("first_published") or p.get("updated_at") or ""
            age = age_days(str(posted)[:10])
            if age is not None and age > max_age:
                continue
            candidates.append(p)

        # Keep detail fetches bounded per board.
        candidates = candidates[:12]
        for p in candidates:
            job_id = p.get("id")
            content = ""
            if job_id:
                try:
                    d = session.get(
                        DETAIL_URL.format(token=token, job_id=job_id),
                        timeout=timeout,
                    )
                    if d.status_code == 200:
                        content = d.json().get("content", "") or ""
                except Exception:  # noqa: BLE001
                    content = ""
                polite_sleep(0.1)

            location = clean((p.get("location") or {}).get("name", ""))
            jobs.append(
                make_job(
                    source=f"greenhouse:{token}",
                    company=name,
                    title=p.get("title", ""),
                    location=location,
                    url=p.get("absolute_url", ""),
                    posted_date=p.get("first_published") or p.get("updated_at") or "",
                    description=content,
                    employment_type="Full-time",
                )
            )
        log(f"    greenhouse:{token} -> {len(postings)} listed, {len(candidates)} relevant")

    return jobs
