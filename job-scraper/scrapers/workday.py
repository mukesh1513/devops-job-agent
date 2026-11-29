"""Workday CXS job board scraper (used by Adobe, Salesforce, NVIDIA, Accenture, ...)."""
from .base import get, post, parse_date, make_record


def scrape(company, cfg):
    host = cfg["host"]
    tenant = cfg["tenant"]
    site = cfg["site"]
    url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Accept-Language": "en-US",
    }

    records = []
    offset = 0
    limit = 20  # Workday rejects limit > 20
    for page in range(6):  # cap at 120 jobs per company
        r = post(url, headers=headers,
                 json={"appliedFacets": {}, "limit": limit, "offset": offset,
                       "searchText": ""})
        if r.status_code != 200:
            print(f"  [{company}] Workday error {r.status_code}: {r.text[:150]}")
            break
        data = r.json()
        postings = data.get("jobPostings") or []
        if not postings:
            break
        for job in postings:
            title = job.get("title", "")
            locations = job.get("locationsText") or job.get("locations", [])
            if isinstance(locations, list):
                locations = ", ".join(locations)
            if not locations and job.get("bulletFields"):
                bullet = job.get("bulletFields") or []
                locations = ", ".join(b for b in bullet if b and not b.startswith("R") and b != title)
            posted = parse_date(job.get("postedOn"))
            path = job.get("externalPath", "")
            job_url = f"https://{host}/en-US/{site}{path}" if path else ""
            records.append(make_record(
                company, cfg.get("category", "Unknown"), title, locations,
                posted, None, job_url, "Workday"))
        total = data.get("total", 0)
        offset += limit
        if offset >= total:
            break
    return records
