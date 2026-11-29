"""Generic HTML career-page scraper.

Tries, in order:
  1. JSON-LD JobPosting structured data embedded in the page
  2. Common job-card markup (links whose text/heading looks like a job title)
"""
import json
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from .base import get, parse_date, make_record


def _extract_json_ld(html_text):
    jobs = []
    soup = BeautifulSoup(html_text, "html.parser")
    for tag in soup.find_all("script", {"type": "application/ld+json"}):
        try:
            data = json.loads(tag.string or tag.get_text())
        except (json.JSONDecodeError, TypeError):
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict) and item.get("@type") in ("JobPosting", ["JobPosting"]):
                jobs.append(item)
            if isinstance(item, dict) and item.get("@graph"):
                for g in item["@graph"]:
                    if isinstance(g, dict) and g.get("@type") == "JobPosting":
                        jobs.append(g)
    return jobs


def _looks_like_job_title(text):
    t = text.strip()
    if len(t) < 5 or len(t) > 160:
        return False
    return re.search(r"(engineer|developer|scientist|analyst|manager|designer|architect|"
                     r"consultant|specialist|associate|intern|researcher|lead|head|director|"
                     r"vp|vice president|officer|product|program|tester|qa|devops|data|"
                     r"support|executive|recruit|trainer|writer|analytics|cloud|ai|ml|security)",
                     t, re.I) is not None


def scrape(company, cfg):
    url = cfg["jobsUrl"]
    mode = cfg.get("mode", "generic")
    try:
        r = get(url)
    except Exception as e:
        print(f"  [{company}] HTML error: {e}")
        return []
    if r.status_code != 200:
        print(f"  [{company}] HTML error {r.status_code}")
        return []

    records = []

    # 1) JSON-LD
    for job in _extract_json_ld(r.text):
        title = job.get("title", "")
        location = job.get("jobLocation", {})
        if isinstance(location, dict):
            loc_parts = []
            addr = location.get("address", {})
            if isinstance(addr, dict):
                for k in ("addressLocality", "addressRegion", "addressCountry"):
                    if addr.get(k):
                        loc_parts.append(addr[k])
            location = ", ".join(loc_parts)
        else:
            location = str(location or "")
        posted = parse_date(job.get("datePosted"))
        exp = job.get("experienceRequirements", {})
        if isinstance(exp, dict):
            exp = exp.get("text") or exp.get("minMonths") or ""
        records.append(make_record(
            company, cfg.get("category", "Unknown"), title, location,
            posted, str(exp) if exp else None,
            job.get("url", ""), "JSON-LD"))

    soup = BeautifulSoup(r.text, "html.parser")
    if mode == "google":
        records.extend(_parse_google(soup, company, cfg))
    elif mode == "apple":
        records.extend(_parse_apple(soup, company, cfg))
    else:
        records.extend(_parse_generic(soup, company, cfg, url))

    if not records:
        print(f"  [{company}] No jobs detected in page HTML")
    return records


def _parse_google(soup, company, cfg):
    """Google careers renders job cards server-side (no per-job links, no dates)."""
    records = []
    seen = set()
    for h3 in soup.select("h3.QJPWVe"):
        title = h3.get_text(strip=True)
        if not title or title.lower() in seen:
            continue
        seen.add(title.lower())
        location = ""
        card = h3.find_parent("div", class_="sMn82b") or h3.find_parent("li")
        if card:
            for span in card.find_all("span"):
                txt = span.get_text(strip=True)
                if txt and txt != title and len(txt) < 60 and txt not in ("Google",):
                    location = txt
                    break
        records.append(make_record(
            company, cfg.get("category", "Unknown"), title, location,
            None, None, "", "HTML(Google)"))
    return records


def _parse_apple(soup, company, cfg):
    """Apple careers: job rows contain h3>a title, posted date and location spans."""
    records = []
    for div in soup.select("div.job-list-item"):
        a = div.find("a", href=True)
        if not a:
            continue
        title = a.get_text(strip=True)
        if not title or "See full role description" in title:
            continue
        date_el = div.select_one(".job-posted-date")
        loc_el = div.select_one(".table--advanced-search__location-sub, .job-title-location")
        location = loc_el.get_text(strip=True) if loc_el else ""
        posted = parse_date(date_el.get_text(strip=True)) if date_el else None
        href = a["href"]
        if href.startswith("/"):
            href = "https://jobs.apple.com" + href
        records.append(make_record(
            company, cfg.get("category", "Unknown"), title, location,
            posted, None, href, "HTML(Apple)"))
    return records


def _parse_generic(soup, company, cfg, url):
    records = []
    seen = set()
    for a in soup.find_all("a", href=True):
        h = a.find(["h1", "h2", "h3", "h4"])
        # also handle <h3><a>...</a></h3> nesting
        if h is None:
            for htag in soup.find_all(["h1", "h2", "h3", "h4"]):
                if htag.find("a") is a:
                    h = htag
                    break
        if h and _looks_like_job_title(h.get_text()):
            title = h.get_text().strip()
            key = title.lower()
            if key in seen:
                continue
            seen.add(key)
            href = urljoin(url, a["href"])
            # location: nearest preceding/following element with a geo/city hint
            location = ""
            parent = a.find_parent(["div", "li", "article"])
            if parent:
                for node in parent.find_all(["span", "p", "div", "small"]):
                    txt = node.get_text().strip()
                    if (txt and len(txt) < 80 and re.search(
                            r"(,\s*[A-Z]{2}|india|remote|united states|bangalore|hyderabad|"
                            r"mumbai|chennai|pune|noida|gurgaon|delhi|seattle|san francisco|"
                            r"los angeles|new york|redmond|washington|california|texas)",
                            txt, re.I) and txt != title):
                        location = txt
                        break
            records.append(make_record(
                company, cfg.get("category", "Unknown"), title, location,
                None, None, href, "HTML"))
    return records
