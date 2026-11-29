"""Amazon jobs (amazon.jobs search.json endpoint)."""
from .base import get, parse_date, make_record


def scrape(company, cfg):
    url = cfg.get("jobsUrl") or "https://www.amazon.jobs/en/search.json"
    if "search.json" not in url:
        url = url.replace("/en/search", "/en/search.json")

    records = []
    for page in range(1, 4):  # up to 3 pages (~30 jobs)
        sep = "&" if "?" in url else "?"
        r = get(f"{url}{sep}page={page}&page_size=10")
        if r.status_code != 200:
            print(f"  [{company}] Amazon error {r.status_code}: {r.text[:150]}")
            break
        data = r.json()
        jobs = data.get("jobs") or []
        if not jobs:
            break
        for job in jobs:
            title = job.get("title", "")
            location = job.get("normalized_location") or job.get("city") or ""
            country = job.get("country_code", "")
            if country and country not in str(location):
                location = f"{location}, {country}" if location else country
            posted = parse_date(job.get("posted_date"))
            job_url = job.get("url_next_step") or job.get("job_path") or ""
            if job_url and not job_url.startswith("http"):
                job_url = "https://www.amazon.jobs" + job_url
            records.append(make_record(
                company, cfg.get("category", "Unknown"), title, location,
                posted, None, job_url, "Amazon Jobs"))
        total = data.get("total") or 0
        if page * 10 >= total:
            break
    return records
