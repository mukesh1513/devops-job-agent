"""Adzuna India API (free tier; requires ADZUNA_APP_ID + ADZUNA_APP_KEY)."""
from __future__ import annotations

import os
from typing import Any

from ..utils import age_days
from .base import get_session, make_job, title_matches

URL = "https://api.adzuna.com/v1/api/jobs/in/search/1"


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    app_id = os.environ.get("ADZUNA_APP_ID", "")
    app_key = os.environ.get("ADZUNA_APP_KEY", "")
    if not app_id or not app_key:
        log("    adzuna -> skipped (set ADZUNA_APP_ID and ADZUNA_APP_KEY)")
        return []

    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    jobs: list[dict[str, Any]] = []
    queries = ["devops engineer", "azure devops", "site reliability engineer", "platform engineer"]

    for query in queries:
        params = {
            "app_id": app_id,
            "app_key": app_key,
            "results_per_page": 50,
            "what": query,
            "where": "India",
            "max_days_old": max_age,
            "sort_by": "date",
            "content-type": "application/json",
        }
        try:
            r = session.get(URL, params=params, timeout=timeout)
            if r.status_code != 200:
                log(f"    adzuna:{query} -> HTTP {r.status_code}")
                continue
            postings = r.json().get("results", [])
        except Exception as exc:  # noqa: BLE001
            log(f"    adzuna:{query} -> {type(exc).__name__}: {exc}")
            continue

        kept = 0
        for p in postings:
            title = p.get("title", "")
            if not title_matches(title):
                continue
            posted = p.get("created", "")
            age = age_days(str(posted)[:10])
            if age is not None and age > max_age:
                continue
            salary = ""
            if p.get("salary_min"):
                salary = f"{int(p['salary_min'])}-{int(p.get('salary_max') or p['salary_min'])} INR"
            jobs.append(
                make_job(
                    source="adzuna",
                    company=(p.get("company") or {}).get("display_name", ""),
                    title=title,
                    location=(p.get("location") or {}).get("display_name", ""),
                    url=p.get("redirect_url", ""),
                    posted_date=posted,
                    description=p.get("description", ""),
                    salary=salary,
                    employment_type=p.get("contract_time", ""),
                )
            )
            kept += 1
        log(f"    adzuna:{query} -> {len(postings)} listed, {kept} relevant")

    return jobs
