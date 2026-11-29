"""Amazon.jobs search API (India)."""
from __future__ import annotations

from typing import Any

from ..utils import age_days, clean
from .base import get_session, make_job, title_matches

URL = "https://www.amazon.jobs/en/search.json"


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    jobs: list[dict[str, Any]] = []
    seen: set[str] = set()

    for query in config.get("amazon_queries", ["devops engineer"]):
        params = {
            "base_query": query,
            "country": "IND",
            "result_limit": 50,
            "page": 1,
            "sort": "recent",
        }
        try:
            r = session.get(URL, params=params, timeout=timeout)
            if r.status_code != 200:
                log(f"    amazon:{query} -> HTTP {r.status_code}")
                continue
            postings = r.json().get("jobs", [])
        except Exception as exc:  # noqa: BLE001
            log(f"    amazon:{query} -> {type(exc).__name__}: {exc}")
            continue

        kept = 0
        for p in postings:
            title = p.get("title", "")
            if not title_matches(title):
                continue
            country = (p.get("country_code") or "").upper()
            location = clean(p.get("normalized_location") or p.get("location") or p.get("city") or "")
            if country and country != "IND":
                continue
            if not country and "india" not in location.lower():
                continue
            posted = p.get("posted_date") or ""
            age = age_days(str(posted)[:10])
            if age is not None and age > max_age:
                continue
            path = p.get("job_path") or ""
            if path in seen:
                continue
            seen.add(path)
            url = p.get("url_next_step") or path
            if url and not url.startswith("http"):
                url = "https://www.amazon.jobs" + url
            desc = " ".join(
                filter(
                    None,
                    [
                        p.get("description", ""),
                        p.get("basic_qualifications", ""),
                        p.get("preferred_qualifications", ""),
                    ],
                )
            )
            jobs.append(
                make_job(
                    source="amazon",
                    company=p.get("company_name") or "Amazon",
                    title=title,
                    location=location,
                    url=url,
                    posted_date=posted,
                    description=desc,
                    employment_type=p.get("job_schedule_type", ""),
                )
            )
            kept += 1
        log(f"    amazon:{query} -> {len(postings)} listed, {kept} relevant")

    return jobs
