"""Workday CXS job boards."""
from __future__ import annotations

import time
from typing import Any

from ..utils import age_days, clean
from .base import get_session, make_job, title_matches

QUERIES = ["devops", "cloud engineer", "site reliability", "platform engineer", "kubernetes"]


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    jobs: list[dict[str, Any]] = []

    for company in config.get("workday_companies", []):
        name = company["name"]
        host = company["host"]
        tenant = company["tenant"]
        site = company["site"]
        url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
        seen: set[str] = set()
        kept = 0

        for query in QUERIES:
            try:
                r = session.post(
                    url,
                    json={
                        "appliedFacets": {},
                        "limit": 20,
                        "offset": 0,
                        "searchText": query,
                    },
                    timeout=timeout,
                    headers={"Accept": "application/json", "Content-Type": "application/json"},
                )
                if r.status_code == 429:
                    log(f"    workday:{name} -> rate limited")
                    time.sleep(1.5)
                    continue
                if r.status_code != 200:
                    log(f"    workday:{name} -> HTTP {r.status_code}")
                    break
                try:
                    data = r.json()
                except ValueError:
                    log(f"    workday:{name} -> non-JSON response (rate limited?)")
                    break
                postings = data.get("jobPostings", [])
            except Exception as exc:  # noqa: BLE001
                log(f"    workday:{name} -> {type(exc).__name__}: {exc}")
                break

            for p in postings:
                title = p.get("title", "")
                if not title_matches(title):
                    continue
                path = p.get("externalPath", "")
                if path in seen:
                    continue
                seen.add(path)
                locations = p.get("locationsText") or ""
                if not locations:
                    bullets = p.get("bulletFields") or []
                    locations = ", ".join(
                        str(b) for b in bullets if b and not str(b).startswith("R") and str(b) != title
                    )
                if isinstance(locations, list):
                    locations = ", ".join(str(x) for x in locations)
                posted = p.get("postedOn") or ""
                age = age_days(str(posted)[:10])
                if age is not None and age > max_age:
                    continue
                jobs.append(
                    make_job(
                        source=f"workday:{name.lower().replace(' ', '')}",
                        company=name,
                        title=title,
                        location=clean(locations),
                        url=f"https://{host}/en-US/{site}{path}" if path else "",
                        posted_date=posted,
                        description=" ".join(str(x) for x in (p.get("bulletFields") or [])),
                        employment_type="Full-time",
                    )
                )
                kept += 1
            time.sleep(0.15)

        log(f"    workday:{name} -> {kept} relevant")

    return jobs
