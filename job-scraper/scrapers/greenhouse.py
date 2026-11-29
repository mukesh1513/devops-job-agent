"""Greenhouse job board API scraper (Airbnb, and many other tech companies)."""
from .base import get, parse_date, make_record


def scrape(company, cfg):
    token = cfg["boardToken"]
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs"
    r = get(url)
    if r.status_code != 200:
        print(f"  [{company}] Greenhouse error {r.status_code}: {r.text[:150]}")
        return []

    records = []
    jobs = r.json().get("jobs") or []
    for job in jobs:
        title = job.get("title", "")
        loc = job.get("location") or {}
        location = loc.get("name", "") if isinstance(loc, dict) else str(loc)
        posted = parse_date(job.get("first_published") or job.get("updated_at"))
        job_url = job.get("absolute_url", "")
        records.append(make_record(
            company, cfg.get("category", "Unknown"), title, location,
            posted, None, job_url, "Greenhouse"))
    return records
