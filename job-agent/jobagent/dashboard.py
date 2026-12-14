"""Build a static, host-anywhere dashboard (no server or paid hosting)."""
from __future__ import annotations

import datetime as _dt
import json
import os
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import snapshot, tracking
from .db import DB, STATUSES
from .sources import search_links
from .utils import DASHBOARD_DIR

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


def _merge_jobs(
    seed_jobs: list[dict[str, Any]],
    db_jobs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Merge the committed baseline with the current run's database.

    A job present in both is taken from the database, so fresh data wins.
    Seed-only jobs get an ``S`` display id; database jobs keep their local id.
    """
    merged: dict[str, dict[str, Any]] = {}
    seed_fingerprints: set[str] = set()

    for job in seed_jobs:
        fingerprint = job.get("fingerprint")
        if not fingerprint:
            continue
        seed_fingerprints.add(fingerprint)
        row = dict(job)
        row["baseline"] = True
        row["display_id"] = f"S{job['id']}" if job.get("id") is not None else "S"
        merged[fingerprint] = row

    for job in db_jobs:
        fingerprint = job.get("fingerprint")
        if not fingerprint:
            continue
        row = dict(job)
        row["baseline"] = fingerprint in seed_fingerprints
        row["display_id"] = str(job.get("id") or "")
        merged[fingerprint] = row

    return list(merged.values())


def _build_stats(jobs: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {status: 0 for status in STATUSES}
    for job in jobs:
        status = job.get("status") or "new"
        counts[status] = counts.get(status, 0) + 1

    total = len(jobs)
    scores = [int(job.get("score") or 0) for job in jobs]
    high = sum(1 for score in scores if score >= 70)
    average = round(sum(scores) / total, 1) if total else 0
    applied = sum(counts.get(status, 0) for status in ("applied", "interview", "offer"))
    interviews = sum(counts.get(status, 0) for status in ("interview", "offer"))

    return {
        "total_jobs": total,
        "high_matches": high,
        "avg_score": average,
        "applied": applied,
        "interviews": interviews,
        "status_counts": counts,
    }


def _string_list(value: Any, limit: int = 12) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        return []
    items: list[str] = []
    for item in value:
        text = str(item).strip()
        if text and text not in items:
            items.append(text)
        if len(items) >= limit:
            break
    return items


def build(db: DB, profile: dict[str, Any], config: dict[str, Any], log=print) -> Path:
    seed_jobs, seed_meta = snapshot.load_seed()
    jobs = _merge_jobs(seed_jobs, db.list_jobs(min_score=0, limit=1000))
    jobs = tracking.apply_to_jobs(jobs)
    stats = _build_stats(jobs)

    public_jobs = []
    for job in jobs:
        public_jobs.append(
            {
                "id": job.get("id"),
                "display_id": job.get("display_id") or str(job.get("id") or ""),
                "fingerprint": job.get("fingerprint", ""),
                "company": job.get("company", ""),
                "title": job.get("title", ""),
                "location": job.get("location", ""),
                "url": job.get("url", ""),
                "source": job.get("source", ""),
                "posted_date": job.get("posted_date", ""),
                "score": int(job.get("score") or 0),
                "status": job.get("status") or "new",
                "reasons": job.get("score_reasons") or job.get("reasons") or [],
                "missing": job.get("missing_skills") or job.get("missing") or [],
                "salary": job.get("salary", ""),
                "employment_type": job.get("employment_type", ""),
                "has_pack": bool(job.get("has_pack")) or bool(job.get("pack_path")),
                "applied_at": job.get("applied_at", ""),
                "follow_up_at": job.get("follow_up_at", ""),
                "baseline": bool(job.get("baseline")),
                "tracked_only": bool(job.get("tracked_only")),
            }
        )

    public_jobs.sort(
        key=lambda job: (int(job.get("score") or 0), str(job.get("posted_date") or "")),
        reverse=True,
    )

    links = search_links(config)
    sources = sorted({job["source"] for job in public_jobs if job["source"]})
    tracking_count = len(tracking.load())

    repo_slug = str(config.get("repo", "") or "").strip().strip("/")
    repo_owner = repo_slug.split("/")[0] if "/" in repo_slug else ""
    actions_url = (
        f"https://github.com/{repo_slug}/actions/workflows/job-agent.yml"
        if repo_slug
        else ""
    )
    docs_enabled = os.environ.get("JOB_AGENT_DOCS", "").lower() in {
        "1",
        "true",
        "yes",
        "enabled",
        "on",
    }

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("dashboard.html")
    jobs_json = json.dumps(public_jobs, ensure_ascii=False).replace("</", "<\\/")
    links_json = json.dumps(links, ensure_ascii=False).replace("</", "<\\/")
    stats_json = json.dumps(stats, ensure_ascii=False)

    html = template.render(
        name=profile.get("name", "Candidate"),
        headline=profile.get("headline", ""),
        location=profile.get("location", ""),
        target_salary=" - ".join(str(x) for x in (profile.get("expected_salary_lpa") or [])) + " LPA"
        if profile.get("expected_salary_lpa")
        else "",
        target_titles=_string_list(profile.get("target_titles")),
        preferred_locations=_string_list(profile.get("preferred_locations"), limit=8),
        years_experience=profile.get("years_experience") or "",
        jobs_json=jobs_json,
        links_json=links_json,
        stats_json=stats_json,
        sources=sources,
        generated_at=_dt.datetime.now().strftime("%d %b %Y, %I:%M %p"),
        job_count=len(public_jobs),
        snapshot_at=seed_meta.get("snapshot_at", ""),
        seed_count=seed_meta.get("count", 0),
        tracking_count=tracking_count,
        repo_slug=repo_slug,
        repo_owner=repo_owner,
        actions_url=actions_url,
        docs_enabled=docs_enabled,
    )

    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    index = DASHBOARD_DIR / "index.html"
    index.write_text(html, encoding="utf-8")
    (DASHBOARD_DIR / "jobs.json").write_text(
        json.dumps(
            {
                "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
                "snapshot_at": seed_meta.get("snapshot_at", ""),
                "stats": stats,
                "jobs": public_jobs,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (DASHBOARD_DIR / "README.txt").write_text(
        "This folder is a static site. Open index.html locally, or deploy the folder "
        "to GitHub Pages, Cloudflare Pages, or Netlify for free.\n"
        "No server, database, or paid hosting is required.\n"
        "Resumes and cover letters are never included here. The GitHub Action uploads "
        "them as a separate encrypted artifact.\n",
        encoding="utf-8",
    )
    (DASHBOARD_DIR / "robots.txt").write_text(
        "User-agent: *\nDisallow: /\n",
        encoding="utf-8",
    )

    log(f"Dashboard written to {index}")
    log(
        f"  {len(public_jobs)} jobs "
        f"({seed_meta.get('count', 0)} baseline, {tracking_count} tracked) "
        f"| open: file:///{index.as_posix()}"
    )
    return index
