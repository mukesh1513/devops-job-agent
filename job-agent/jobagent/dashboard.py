"""Build a static, host-anywhere dashboard (no server or paid hosting)."""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .db import DB
from .sources import search_links
from .utils import DASHBOARD_DIR, load_json

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


def build(db: DB, profile: dict[str, Any], config: dict[str, Any], log=print) -> Path:
    jobs = db.list_jobs(min_score=0, limit=1000)
    stats = db.stats()

    public_jobs = []
    for job in jobs:
        public_jobs.append(
            {
                "id": job["id"],
                "company": job.get("company", ""),
                "title": job.get("title", ""),
                "location": job.get("location", ""),
                "url": job.get("url", ""),
                "source": job.get("source", ""),
                "posted_date": job.get("posted_date", ""),
                "score": job.get("score", 0),
                "status": job.get("status") or "new",
                "reasons": job.get("score_reasons") or [],
                "missing": job.get("missing_skills") or [],
                "salary": job.get("salary", ""),
                "employment_type": job.get("employment_type", ""),
                "has_pack": bool(job.get("pack_path")),
                "applied_at": job.get("applied_at", ""),
            }
        )

    links = search_links(config)
    sources = sorted({j["source"] for j in public_jobs if j["source"]})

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
        jobs_json=jobs_json,
        links_json=links_json,
        stats_json=stats_json,
        sources=sources,
        generated_at=_dt.datetime.now().strftime("%d %b %Y, %I:%M %p"),
        job_count=len(public_jobs),
    )

    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    index = DASHBOARD_DIR / "index.html"
    index.write_text(html, encoding="utf-8")
    (DASHBOARD_DIR / "jobs.json").write_text(
        json.dumps(
            {
                "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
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
        "No server, database, or paid hosting is required.\n",
        encoding="utf-8",
    )

    log(f"Dashboard written to {index}")
    log(f"  {len(public_jobs)} jobs | open: file:///{index.as_posix()}")
    return index
