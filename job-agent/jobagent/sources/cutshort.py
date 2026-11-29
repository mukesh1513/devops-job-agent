"""Cutshort (India) job listings via public JSON-LD.

The listing page exposes an ItemList of job URLs; each detail page exposes a
schema.org JobPosting. Only relevant titles are opened, keeping requests low.
"""
from __future__ import annotations

import json
from typing import Any

from bs4 import BeautifulSoup

from ..utils import clean
from .base import get_session, make_job, polite_sleep, title_matches

LIST_URL = "https://cutshort.io/jobs/devops-jobs"
MAX_DETAILS = 15


def _ld_objects(soup: BeautifulSoup) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "{}")
        except (TypeError, ValueError):
            continue
        if isinstance(data, list):
            out.extend(x for x in data if isinstance(x, dict))
        elif isinstance(data, dict):
            if "@graph" in data and isinstance(data["@graph"], list):
                out.extend(x for x in data["@graph"] if isinstance(x, dict))
            out.append(data)
    return out


def _location(job_location: Any) -> str:
    if isinstance(job_location, list):
        parts = [_location(x) for x in job_location]
        return ", ".join(p for p in parts if p)
    if not isinstance(job_location, dict):
        return ""
    address = job_location.get("address") or {}
    if isinstance(address, dict):
        bits = [
            address.get("addressLocality"),
            address.get("addressRegion"),
            address.get("addressCountry"),
        ]
        return clean(", ".join(str(b) for b in bits if b and b != "IN"))
    return clean(str(address))


def fetch(config: dict[str, Any], timeout: int = 30, log=print) -> list[dict[str, Any]]:
    session = get_session()
    try:
        r = session.get(LIST_URL, timeout=timeout)
        if r.status_code != 200:
            log(f"    cutshort -> HTTP {r.status_code}")
            return []
    except Exception as exc:  # noqa: BLE001
        log(f"    cutshort -> {type(exc).__name__}: {exc}")
        return []

    soup = BeautifulSoup(r.text, "html.parser")
    urls: list[tuple[str, str]] = []
    for obj in _ld_objects(soup):
        if obj.get("@type") != "ItemList":
            continue
        for item in obj.get("itemListElement", []):
            if not isinstance(item, dict):
                continue
            name = item.get("name", "")
            url = item.get("url", "")
            if url and title_matches(name):
                urls.append((name, url))

    # Dedupe, keep order.
    seen = set()
    urls = [(n, u) for n, u in urls if not (u in seen or seen.add(u))]
    urls = urls[:MAX_DETAILS]

    jobs: list[dict[str, Any]] = []
    for _, url in urls:
        try:
            d = session.get(url, timeout=timeout)
            if d.status_code != 200:
                continue
            detail = BeautifulSoup(d.text, "html.parser")
        except Exception:  # noqa: BLE001
            continue

        posting = next((x for x in _ld_objects(detail) if x.get("@type") == "JobPosting"), None)
        if not posting:
            continue

        company = (posting.get("hiringOrganization") or {}).get("name", "")
        jobs.append(
            make_job(
                source="cutshort",
                company=company,
                title=posting.get("title", ""),
                location=_location(posting.get("jobLocation")),
                url=url,
                posted_date=posting.get("datePosted", ""),
                description=posting.get("description", ""),
                employment_type=", ".join(posting.get("employmentType", []) or []),
            )
        )
        polite_sleep(0.25)

    log(f"    cutshort -> {len(urls)} relevant listings, {len(jobs)} with details")
    return jobs
