"""Shared helpers for the job agent."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import unicodedata
from html import unescape
from pathlib import Path
from typing import Any, Iterable

from bs4 import BeautifulSoup

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
PROFILE_DIR = BASE_DIR / "profile"
DASHBOARD_DIR = BASE_DIR / "dashboard"

for _d in (DATA_DIR, OUTPUT_DIR, PROFILE_DIR, DASHBOARD_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def load_env_file(path: str | Path | None = None) -> None:
    """Load KEY=VALUE pairs from .env without adding a dependency.

    Real environment variables win, so shell/CI settings are never overridden.
    """
    env_path = Path(path) if path else BASE_DIR / ".env"
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


load_env_file()


def load_json(path: str | Path, default: Any = None) -> Any:
    p = Path(path)
    if not p.exists():
        return default
    with p.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def save_json(path: str | Path, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def strip_html(value: str | None, limit: int | None = None) -> str:
    if not value:
        return ""
    text = unescape(str(value))
    soup = BeautifulSoup(text, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    text = soup.get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "..."
    return text


def clean(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def slugify(value: str, max_len: int = 60) -> str:
    value = unicodedata.normalize("NFKD", str(value))
    value = value.encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return value[:max_len].rstrip("-") or "item"


def fingerprint(company: str, title: str, location: str, url: str) -> str:
    raw = "|".join(
        [
            clean(company).lower(),
            re.sub(r"[^a-z0-9]+", " ", clean(title).lower()).strip(),
            clean(location).lower(),
            clean(url).split("?")[0].lower(),
        ]
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


_RELATIVE_RE = re.compile(
    r"(\d+)\s*(minute|hour|day|week|month)s?\s+ago", re.IGNORECASE
)


def parse_date(value: Any) -> str:
    """Return YYYY-MM-DD, or '' when unknown. Accepts ISO, epoch ms/s, and
    relative strings such as 'Posted 2 days ago'."""
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        try:
            ts = float(value)
            if ts > 10_000_000_000:
                ts /= 1000.0
            return _dt.datetime.utcfromtimestamp(ts).date().isoformat()
        except (ValueError, OSError, OverflowError):
            return ""

    text = str(value).strip()
    if not text:
        return ""

    # ISO datetime / date
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

    # Epoch as string
    if re.fullmatch(r"\d{10,13}", text):
        return parse_date(int(text))

    low = text.lower()
    if "today" in low or "just posted" in low:
        return _dt.date.today().isoformat()
    if "yesterday" in low:
        return (_dt.date.today() - _dt.timedelta(days=1)).isoformat()

    m = _RELATIVE_RE.search(low)
    if m:
        n = int(m.group(1))
        unit = m.group(2).lower()
        mult = {"minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30}[unit]
        return (_dt.date.today() - _dt.timedelta(days=n * mult)).isoformat()

    # 30+ days ago
    if "30+" in low and "day" in low:
        return (_dt.date.today() - _dt.timedelta(days=31)).isoformat()

    for fmt in ("%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y", "%m/%d/%Y"):
        try:
            return _dt.datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def age_days(posted: str) -> int | None:
    if not posted:
        return None
    try:
        d = _dt.date.fromisoformat(posted)
    except ValueError:
        return None
    return max((_dt.date.today() - d).days, 0)


def contains_any(text: str, terms: Iterable[str]) -> list[str]:
    """Return terms found in text. Word-boundary aware, case-insensitive."""
    low = (text or "").lower()
    found = []
    for term in terms:
        t = term.lower().strip()
        if not t:
            continue
        pattern = r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])"
        if re.search(pattern, low):
            found.append(term)
    return found


def extract_years(text: str) -> tuple[int | None, int | None]:
    """Find the experience requirement, e.g. '3-5 years' or '5+ years'.

    Job posts often list a hard requirement ("5+ years in SRE") and then a
    softer tool requirement ("3-5 years with Kubernetes"). Prefer the mention
    closest to the word "experience" instead of whichever pattern happens to
    match first.
    """
    low = (text or "").lower()

    candidates: list[tuple[int, int | None, int | None]] = []
    range_spans: list[tuple[int, int]] = []

    for m in re.finditer(r"(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*\+?\s*years?", low):
        candidates.append((m.start(), int(m.group(1)), int(m.group(2))))
        range_spans.append((m.start(), m.end()))

    for pattern in [r"(\d{1,2})\s*\+\s*years?", r"(\d{1,2})\s*years?"]:
        for m in re.finditer(pattern, low):
            # Skip the "5" inside "3-5 years"; the range already covers it.
            if any(start <= m.start() < end for start, end in range_spans):
                continue
            candidates.append((m.start(), int(m.group(1)), None))

    if not candidates:
        return None, None

    experience_positions = [m.start() for m in re.finditer(r"experience", low)]

    def distance(item: tuple[int, int | None, int | None]) -> int:
        if not experience_positions:
            return item[0]
        return min(abs(item[0] - pos) for pos in experience_positions)

    _, low_years, high_years = min(candidates, key=lambda c: (distance(c), c[0]))
    return low_years, high_years


def truncate(text: str, limit: int) -> str:
    text = clean(text)
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "..."


def dedupe(items: Iterable[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        key = item.lower().strip()
        if key and key not in seen:
            seen.add(key)
            out.append(item)
    return out


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)
