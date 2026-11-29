"""Eightfold-based career site scraper (Netflix). Jobs are embedded in the
server-rendered page as a JSON blob (HTML-entity encoded)."""
import re
import json
import html as htmlmod
from .base import get, parse_date, make_record


def _extract_positions(html_text):
    """Find every '"positions": [...]' array in the page and return the largest."""
    dec = htmlmod.unescape(html_text)
    candidates = []
    for m in re.finditer(r'"positions"\s*:\s*\[', dec):
        start = m.end() - 1  # index of '['
        depth = 0
        in_str = False
        for i in range(start, len(dec)):
            ch = dec[i]
            if ch == '"':
                in_str = not in_str
            if in_str:
                continue
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    try:
                        candidates.append(json.loads(dec[start:i + 1]))
                    except json.JSONDecodeError:
                        pass
                    break
    if not candidates:
        return []
    return max(candidates, key=len)


def scrape(company, cfg):
    url = cfg["jobsUrl"]
    r = get(url)
    if r.status_code != 200:
        print(f"  [{company}] Eightfold error {r.status_code}")
        return []

    data = _extract_positions(r.text)
    if not data:
        print(f"  [{company}] No embedded job JSON found")
        return []

    records = []
    for job in data:
        title = job.get("posting_name") or job.get("name", "")
        location = job.get("location", "")
        ts = job.get("t_create") or job.get("t_update")
        posted = None
        if ts:
            posted = parse_date_from_ts(ts)
        job_url = f"https://explore.jobs.netflix.net/careers/job/{job.get('id')}"
        records.append(make_record(
            company, cfg.get("category", "Unknown"), title, location,
            posted, None, job_url, "Eightfold"))
    return records


def parse_date_from_ts(ts):
    import datetime
    try:
        return datetime.datetime.fromtimestamp(int(ts)).date()
    except (ValueError, OSError):
        return None
