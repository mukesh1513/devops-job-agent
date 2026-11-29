"""Shared source helpers."""
from __future__ import annotations

import os
import re
import time
from typing import Any

import requests

from ..utils import clean, fingerprint, parse_date, strip_html

VERIFY_TLS = os.environ.get("JOB_AGENT_VERIFY_TLS", "1") != "0"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

TITLE_HINTS = [
    "devops",
    "dev ops",
    "sre",
    "site reliability",
    "platform engineer",
    "platform engineering",
    "cloud engineer",
    "cloud infrastructure",
    "infrastructure engineer",
    "infrastructure",
    "kubernetes",
    "k8s",
    "ci/cd",
    "cicd",
    "build engineer",
    "release engineer",
    "automation engineer",
    "observability",
    "aiops",
    "llmops",
    "systems engineer",
    "linux administrator",
    "production engineer",
]


def get_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": UA,
            "Accept": "application/json, text/html, */*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
    )
    return s


def title_matches(title: str, hints: list[str] | None = None) -> bool:
    low = (title or "").lower()
    return any(h in low for h in (hints or TITLE_HINTS))


def make_job(
    *,
    source: str,
    company: str,
    title: str,
    location: str = "",
    url: str = "",
    posted_date: Any = "",
    description: str = "",
    salary: str = "",
    employment_type: str = "",
    remote: bool = False,
) -> dict[str, Any]:
    company = clean(company)
    title = clean(title)
    location = clean(location)
    url = clean(url)
    return {
        "source": source,
        "company": company,
        "title": title,
        "location": location,
        "url": url,
        "posted_date": parse_date(posted_date),
        "description": strip_html(description, limit=14000),
        "salary": clean(salary),
        "employment_type": clean(employment_type),
        "remote": bool(remote) or "remote" in location.lower(),
        # URL is deliberately excluded so the same posting from two sources
        # (e.g. Greenhouse + Adzuna) collapses into one row.
        "fingerprint": fingerprint(company, title, location, ""),
    }


def polite_sleep(seconds: float = 0.2) -> None:
    time.sleep(seconds)


def looks_india_or_remote(location: str) -> bool:
    low = (location or "").lower().strip()
    if not low:
        return True

    india = [
        "india", "bangalore", "bengaluru", "hyderabad", "chennai", "pune",
        "mumbai", "gurgaon", "gurugram", "noida", "delhi", "coimbatore", "trichy",
    ]
    if any(x in low for x in india):
        return True

    # Remote roles that explicitly include India/APAC or are location-agnostic.
    remote_ok = ["worldwide", "anywhere", "global", "apac", "asia", "remote - india", "remote, india"]
    if any(x in low for x in remote_ok):
        return True

    if "remote" in low:
        # Reject clearly geo-restricted remote roles.
        restricted = [
            "united states", "usa", "u.s.", "canada", "united kingdom", "uk only",
            "europe", "emea", "germany", "france", "netherlands", "ireland",
            "poland", "spain", "portugal", "australia", "singapore", "japan",
            "brazil", "mexico", "argentina", "us only", "canada only",
        ]
        if any(x in low for x in restricted):
            return False
        return True

    return False


def is_us_only(location: str) -> bool:
    low = (location or "").lower()
    us = ["united states", "usa", "u.s.", "us-remote", "remote (us)", "remote - us", "remote, us", "us remote", "new york", "san francisco", "seattle", "austin", "boston", "chicago", "denver", "atlanta", "dallas", "los angeles"]
    non_us = ["india", "europe", "emea", "apac", "asia", "worldwide", "global", "remote - india", "united kingdom", "germany", "singapore", "australia"]
    if re.search(r"\bus\b", low) and not any(x in low for x in non_us):
        return True
    return any(x in low for x in us) and not any(x in low for x in non_us)


def clean_location(location: str) -> str:
    return re.sub(r"\s+", " ", (location or "").replace("|", ",")).strip(" ,")
