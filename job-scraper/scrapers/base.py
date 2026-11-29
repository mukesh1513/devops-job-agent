"""Shared helpers: HTTP requests, date parsing, experience-level extraction."""
import re
import requests
import datetime
import warnings

warnings.filterwarnings("ignore")

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

HEADERS = {
    "User-Agent": UA,
    "Accept": "application/json, text/html, */*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def get(url, **kwargs):
    kwargs.setdefault("timeout", 40)
    kwargs.setdefault("verify", False)
    return SESSION.get(url, **kwargs)


def post(url, **kwargs):
    kwargs.setdefault("timeout", 40)
    kwargs.setdefault("verify", False)
    return SESSION.post(url, **kwargs)


# --------------------------------------------------------------------------
# Date handling
# --------------------------------------------------------------------------

RELATIVE_DAYS = {
    "today": 0, "today.": 0, "yesterday": 1, "just now": 0,
    "1 day ago": 1, "2 days ago": 2, "3 days ago": 3, "4 days ago": 4,
    "5 days ago": 5, "6 days ago": 6, "7 days ago": 7,
    "8 days ago": 8, "9 days ago": 9, "10 days ago": 10,
    "11 days ago": 11, "12 days ago": 12, "13 days ago": 13,
    "14 days ago": 14, "15 days ago": 15, "20 days ago": 20,
    "30 days ago": 30, "one month ago": 30,
}


def parse_date(value):
    """Parse a date string into a datetime.date or None. Handles ISO strings,
    'Posted Today'/'1 day ago' style relative text and YYYY-MM-DD."""
    if not value:
        return None
    value = str(value).strip()
    low = value.lower()

    if low in RELATIVE_DAYS:
        return (datetime.date.today() - datetime.timedelta(days=RELATIVE_DAYS[low]))

    m = re.search(r"(\d+)\s+(day|days|week|weeks|month|months)\s+ago", low)
    if m:
        n = int(m.group(1))
        unit = m.group(2)
        mult = {"day": 1, "days": 1, "week": 7, "weeks": 7, "month": 30, "months": 30}
        return datetime.date.today() - datetime.timedelta(days=n * mult[unit])

    m = re.search(r"(posted|posted on|released)?\s*([A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})", value)
    if m:
        try:
            return datetime.datetime.strptime(m.group(2), "%B %d, %Y").date()
        except ValueError:
            try:
                return datetime.datetime.strptime(m.group(2), "%b %d, %Y").date()
            except ValueError:
                pass

    m = re.search(r"\d{4}-\d{2}-\d{2}", value)
    if m:
        try:
            return datetime.datetime.strptime(m.group(0), "%Y-%m-%d").date()
        except ValueError:
            pass

    m = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", value)
    if m:
        try:
            return datetime.date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
        except ValueError:
            pass

    return None


def within_days(posted_date, days):
    if posted_date is None:
        return None  # unknown - caller decides
    return (datetime.date.today() - posted_date).days <= days


# --------------------------------------------------------------------------
# Experience level extraction
# --------------------------------------------------------------------------

SENIORITY_KEYWORDS = [
    (10, ["senior", "sênior", "sr.", "snr", " sr "]),
    (5, ["staff", "principal", "lead", "manager", "director", "architect",
         "head of", "gerente", "diretor", "coordinator", "coordenador"]),
    (3, ["experienced", "mid-level", "mid level", "intermediate", "pleno",
         "specialist", "especialista", "consultor"]),
    (1, ["entry", "junior", "júnior", "jr.", "graduate", "intern", "fresher",
         "trainee", "new grad", "associate", "estágio", "estagiário"]),
]

YEARS_RE = re.compile(
    r"(\d{1,2})\s*(?:\+|to|-)\s*(\d{1,2})\s*years?|(\d{1,2})\s*(?:\+|to)\s*years?|(\d{1,2})\s*years?"
)


def extract_experience(title, description=""):
    """Return a readable experience string, e.g. '5-8 years' or 'Senior'."""
    text = f"{title} {description or ''}"
    low = text.lower()

    years = YEARS_RE.search(text)
    if years:
        a, b, c, d = years.groups()
        if a and b:
            return f"{a}-{b} years"
        return f"{c or d}+ years"

    score = 0
    best = None
    for score_val, kws in SENIORITY_KEYWORDS:
        for kw in kws:
            if kw in low:
                if score_val > score:
                    score = score_val
                    best = kw
    if best:
        display = {"sênior": "Senior", "sr.": "Senior", "snr": "Senior",
                   " sr ": "Senior", "júnior": "Junior", "jr.": "Junior",
                   "estágio": "Intern", "estagiário": "Intern",
                   "gerente": "Manager", "diretor": "Director",
                   "coordenador": "Coordinator", "pleno": "Mid-level",
                   "especialista": "Specialist", "consultor": "Consultant"}
        return display.get(best, best.strip(".").capitalize())
    return "Not specified"


# --------------------------------------------------------------------------
# Output record helper
# --------------------------------------------------------------------------

def make_record(company, category, job_title, location, posted_on, experience,
                job_url, source):
    return {
        "Company": company,
        "Category": category,
        "Job Title": job_title,
        "Location": location or "",
        "Posted Date": posted_on.isoformat() if posted_on else "Unknown",
        "Experience": experience or "",
        "Job URL": job_url or "",
        "Source": source,
    }
