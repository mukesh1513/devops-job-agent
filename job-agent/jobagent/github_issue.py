"""Apply a dashboard tracking update from a GitHub issue.

The public dashboard has no backend. Each job card links to a pre-filled
GitHub issue containing a base64 marker. This module validates that marker and
updates ``data/tracking.json``. The workflow only runs for the repository
owner, so a stranger cannot change the tracker.
"""
from __future__ import annotations

import base64
import datetime as _dt
import json
import re
from typing import Any

from . import snapshot, tracking
from .db import DB, STATUSES

MARKER_RE = re.compile(r"<!--\s*track:([A-Za-z0-9+/=_-]+)\s*-->")
FINGERPRINT_RE = re.compile(r"^[0-9a-f]{40}$")
MAX_BODY = 20_000


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def _text(value: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def parse_body(body: str) -> dict[str, Any] | None:
    """Return the validated tracking payload, or None for unrelated issues."""
    if not body or len(body) > MAX_BODY:
        return None

    match = MARKER_RE.search(body)
    if not match:
        return None

    raw = match.group(1)
    raw += "=" * (-len(raw) % 4)
    try:
        decoded = base64.b64decode(raw, altchars=b"-_").decode("utf-8")
        payload = json.loads(decoded)
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return None

    if not isinstance(payload, dict):
        return None

    fingerprint = _text(payload.get("fingerprint"), 40).lower()
    status = _text(payload.get("status"), 20).lower()
    if not FINGERPRINT_RE.fullmatch(fingerprint) or status not in STATUSES:
        return None

    return {
        "fingerprint": fingerprint,
        "status": status,
        "company": _text(payload.get("company"), 160),
        "title": _text(payload.get("title"), 200),
        "url": _text(payload.get("url"), 500),
        "location": _text(payload.get("location"), 160),
        "source": _text(payload.get("source"), 80),
        "posted_date": _text(payload.get("posted_date"), 40),
        "score": max(0, min(100, int(payload.get("score") or 0))),
    }


def apply(body: str, db: DB | None = None) -> dict[str, Any]:
    """Record one status update. Never raises for a malformed issue body."""
    try:
        payload = parse_body(body)
        if not payload:
            return {
                "ok": False,
                "message": "No valid tracking marker found in this issue.",
            }

        fingerprint = payload["fingerprint"]
        job: dict[str, Any] | None = snapshot.find_job(fingerprint)
        if job is None and db is not None:
            job = db.get_job_by_fingerprint(fingerprint)

        # A fresh posting may not be in the committed baseline yet. The marker
        # already carries its public fields, so record it from the marker.
        if job is None:
            job = {
                "fingerprint": fingerprint,
                "company": payload["company"],
                "title": payload["title"],
                "url": payload["url"],
                "location": payload["location"],
                "source": payload["source"],
                "posted_date": payload["posted_date"],
                "score": payload["score"],
            }

        status = payload["status"]
        existing = tracking.load().get(fingerprint, {})
        applied_at = existing.get("applied_at", "")
        follow_up_at = existing.get("follow_up_at", "")
        now = _now()

        if status in tracking.APPLIED_STATUSES and not applied_at:
            applied_at = now
        if status == "applied" and not follow_up_at:
            follow_up_at = (_dt.date.today() + _dt.timedelta(days=7)).isoformat()

        tracking.record(
            job,
            status,
            applied_at=applied_at,
            follow_up_at=follow_up_at,
            has_pack=bool(job.get("has_pack") or job.get("pack_path") or existing.get("has_pack")),
        )

        company = job.get("company", "this role")
        title = job.get("title", "")
        return {
            "ok": True,
            "status": status,
            "company": company,
            "title": title,
            "fingerprint": fingerprint,
            "message": f"Marked {company} - {title} as **{status}**.",
        }
    except Exception as exc:  # noqa: BLE001 - the workflow reports the message
        return {"ok": False, "message": f"Tracking update failed: {exc}"}
