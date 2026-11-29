"""Ashby public job boards (used by Supabase, Linear, OpenAI, Notion, ...)."""
from __future__ import annotations

from typing import Any

from ..utils import age_days, clean
from .base import get_session, make_job, title_matches

URL = "https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true"


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    jobs: list[dict[str, Any]] = []

    for board in config.get("ashby_boards", []):
        token = board["token"]
        name = board.get("name", token)
        try:
            r = session.get(URL.format(token=token), timeout=timeout)
            if r.status_code != 200:
                log(f"    ashby:{token} -> HTTP {r.status_code}")
                continue
            postings = r.json().get("jobs", [])
        except Exception as exc:  # noqa: BLE001
            log(f"    ashby:{token} -> {type(exc).__name__}: {exc}")
            continue

        kept = 0
        for p in postings:
            title = p.get("title", "")
            if not title_matches(title):
                continue
            posted = p.get("publishedAt") or ""
            age = age_days(str(posted)[:10])
            if age is not None and age > max_age:
                continue

            location = clean(p.get("location", ""))
            secondary = p.get("secondaryLocations") or []
            if secondary:
                extras = []
                for s in secondary:
                    if isinstance(s, dict):
                        extras.append(s.get("location", ""))
                    else:
                        extras.append(str(s))
                extras = [clean(x) for x in extras if x]
                if extras:
                    location = ", ".join([location] + extras[:3]).strip(", ")

            jobs.append(
                make_job(
                    source=f"ashby:{token}",
                    company=name,
                    title=title,
                    location=location,
                    url=p.get("jobUrl") or p.get("applyUrl") or "",
                    posted_date=posted,
                    description=p.get("descriptionPlain") or p.get("descriptionHtml") or "",
                    employment_type=p.get("employmentType", ""),
                    remote=bool(p.get("isRemote")),
                )
            )
            kept += 1
        log(f"    ashby:{token} -> {len(postings)} listed, {kept} relevant")

    return jobs
