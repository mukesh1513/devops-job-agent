"""Lever public postings API."""
from __future__ import annotations

from typing import Any

from ..utils import age_days, clean
from .base import get_session, make_job, title_matches

URL = "https://api.lever.co/v0/postings/{token}?mode=json"


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    session = get_session()
    max_age = int(config.get("max_age_days", 21))
    jobs: list[dict[str, Any]] = []

    for board in config.get("lever_boards", []):
        token = board["token"]
        name = board.get("name", token)
        try:
            r = session.get(URL.format(token=token), timeout=timeout)
            if r.status_code != 200:
                log(f"    lever:{token} -> HTTP {r.status_code}")
                continue
            postings = r.json()
        except Exception as exc:  # noqa: BLE001
            log(f"    lever:{token} -> {type(exc).__name__}: {exc}")
            continue

        kept = 0
        for p in postings:
            title = p.get("text", "")
            if not title_matches(title):
                continue
            posted = p.get("createdAt") or ""
            age = age_days(str(posted)[:10])
            if age is not None and age > max_age:
                continue
            categories = p.get("categories") or {}
            jobs.append(
                make_job(
                    source=f"lever:{token}",
                    company=name,
                    title=title,
                    location=clean(categories.get("location", "")),
                    url=p.get("hostedUrl") or p.get("applyUrl") or "",
                    posted_date=posted,
                    description=p.get("descriptionPlain") or p.get("description") or "",
                    employment_type=categories.get("commitment", ""),
                    remote="remote" in clean(categories.get("location", "")).lower(),
                )
            )
            kept += 1
        log(f"    lever:{token} -> {len(postings)} listed, {kept} relevant")

    return jobs
