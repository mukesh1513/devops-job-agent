#!/usr/bin/env python3
"""Job Agent CLI.

Examples:
    python run.py pipeline --days 7 --top 8
    python run.py list --min-score 60
    python run.py tailor --job 22
    python run.py apply --job 22 --dry-run
    python run.py dashboard
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from jobagent import github_issue, snapshot, tracking  # noqa: E402
from jobagent.agents import apply as apply_agent  # noqa: E402
from jobagent.agents import interview as interview_agent  # noqa: E402
from jobagent.agents import match as match_agent  # noqa: E402
from jobagent.agents import search as search_agent  # noqa: E402
from jobagent.agents import tailor as tailor_agent  # noqa: E402
from jobagent.agents import tracker  # noqa: E402
from jobagent.dashboard import build as build_dashboard  # noqa: E402
from jobagent.db import DB  # noqa: E402
from jobagent.sources import search_links  # noqa: E402
from jobagent.utils import load_json  # noqa: E402


def _parse_sources(value: str | None) -> list[str] | None:
    if not value:
        return None
    return [x.strip() for x in value.split(",") if x.strip()]


def cmd_search(args, config, profile, db) -> None:
    search_agent.run(
        db,
        config,
        profile,
        days=args.days,
        only=_parse_sources(args.source),
    )


def cmd_match(args, config, profile, db) -> None:
    match_agent.run(db, profile, config)


def cmd_tailor(args, config, profile, db) -> None:
    tailor_agent.run(
        db,
        profile,
        config,
        job_id=args.job,
        top=args.top,
        min_score=args.min_score,
    )


def cmd_pipeline(args, config, profile, db) -> None:
    print("=" * 72)
    print("STEP 1/4  Search")
    print("=" * 72)
    search_agent.run(
        db,
        config,
        profile,
        days=args.days,
        only=_parse_sources(args.source),
    )

    print("\n" + "=" * 72)
    print("STEP 2/4  Match")
    print("=" * 72)
    match_agent.run(db, profile, config)

    if getattr(args, "seed", False):
        imported = snapshot.import_seed(db)
        if imported:
            print(f"Imported {imported} baseline job(s) from data/jobs_seed.json")

    applied_tracking = tracking.apply_to_db(db)
    if applied_tracking:
        print(f"Applied {applied_tracking} status update(s) from data/tracking.json")

    if not args.no_tailor and args.top > 0:
        print("\n" + "=" * 72)
        print("STEP 3/4  Tailor resumes + cover letters")
        print("=" * 72)
        tailor_agent.run(
            db,
            profile,
            config,
            top=args.top,
            min_score=args.min_score,
        )
    else:
        print("\nSTEP 3/4  Skipped tailoring")

    if not args.no_dashboard:
        print("\n" + "=" * 72)
        print("STEP 4/4  Dashboard")
        print("=" * 72)
        build_dashboard(db, profile, config)
    else:
        print("\nSTEP 4/4  Skipped dashboard")

    print("\nDone. Next:")
    print("  python run.py list --min-score 60")
    print("  python run.py apply --job ID --dry-run")
    print("  python run.py dashboard")


def cmd_list(args, config, profile, db) -> None:
    tracker.list_jobs(
        db,
        min_score=args.min_score,
        status=args.status,
        limit=args.limit,
        search=args.search,
    )


def cmd_mark(args, config, profile, db) -> None:
    tokens = list(args.target)
    fingerprint = args.fingerprint

    if len(tokens) == 2 and not fingerprint:
        if not tokens[0].isdigit():
            raise SystemExit("Usage: python run.py mark JOB_ID STATUS")
        job_id = int(tokens[0])
        status = tokens[1]
    elif len(tokens) == 1:
        job_id = None
        status = tokens[0]
    else:
        raise SystemExit(
            "Usage: python run.py mark JOB_ID STATUS\n"
            "   or: python run.py mark --fingerprint FINGERPRINT STATUS"
        )

    if job_id is None and not fingerprint:
        raise SystemExit(
            "Provide a job ID or --fingerprint.\n"
            "Usage: python run.py mark JOB_ID STATUS\n"
            "   or: python run.py mark --fingerprint FINGERPRINT STATUS"
        )

    tracker.mark(
        db,
        status,
        job_id=job_id,
        fingerprint=fingerprint,
        notes=args.notes or "",
        follow_up_days=args.follow_up,
    )


def cmd_stats(args, config, profile, db) -> None:
    tracker.stats(db)


def cmd_followups(args, config, profile, db) -> None:
    tracker.followups(db, days=args.days)


def cmd_links(args, config, profile, db) -> None:
    print("Search links (open manually or use the assisted-apply agent):\n")
    for link in search_links(config):
        print(f"  {link['name']:<16} {link['url']}")


def cmd_apply(args, config, profile, db) -> None:
    apply_agent.run(db, args.job, dry_run=args.dry_run, headless=args.headless)


def cmd_interview(args, config, profile, db) -> None:
    interview_agent.run(db, profile, args.job)


def cmd_dashboard(args, config, profile, db) -> None:
    build_dashboard(db, profile, config)


def cmd_sync(args, config, profile, db) -> None:
    pulled = tracking.apply_to_db(db)
    jobs = db.list_jobs(min_score=0, limit=2000)
    changed = tracking.sync_from_db(jobs)
    seed_path = snapshot.write_seed(jobs)
    index = build_dashboard(db, profile, config)

    print(f"Pulled {pulled} tracked status(es) into the local database.")
    print(f"Wrote {changed} tracked status(es) and {len(jobs)} baseline job(s).")
    print(f"  Tracking : {tracking.TRACKING_FILE}")
    print(f"  Baseline : {seed_path}")
    print(f"  Dashboard: {index}")
    print("Commit job-agent/data/tracking.json and job-agent/data/jobs_seed.json, "
          "then push. The hosted Action rebuilds the dashboard.")


def cmd_seed(args, config, profile, db) -> None:
    jobs = db.list_jobs(min_score=0, limit=5000)
    path = snapshot.write_seed(jobs)
    print(f"Wrote {len(jobs)} baseline job(s) to {path}")


def cmd_track_issue(args, config, profile, db) -> None:
    body = args.body if args.body is not None else os.environ.get("ISSUE_BODY", "")
    result = github_issue.apply(body, db=db)
    print(json.dumps(result, ensure_ascii=False))

    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as fh:
            fh.write(f"ok={'true' if result.get('ok') else 'false'}\n")
            for key in ("status", "company", "title", "fingerprint", "message"):
                value = str(result.get(key, "")).replace("\n", " ").strip()
                fh.write(f"{key}={value}\n")


def cmd_serve(args, config, profile, db) -> None:
    import http.server
    import socketserver

    from jobagent.utils import DASHBOARD_DIR

    build_dashboard(db, profile, config)
    handler = lambda *a, **kw: http.server.SimpleHTTPRequestHandler(*a, directory=str(DASHBOARD_DIR), **kw)  # noqa: E731
    with socketserver.TCPServer(("127.0.0.1", args.port), handler) as httpd:
        print(f"Dashboard: http://127.0.0.1:{args.port}  (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


def cmd_profile(args, config, profile, db) -> None:
    print(f"Name        : {profile.get('name', '')}")
    print(f"Headline    : {profile.get('headline', '')}")
    print(f"Location    : {profile.get('location', '')}")
    print(f"Experience  : {profile.get('years_experience', '')} years")
    print(f"Target roles: {', '.join(profile.get('target_titles', [])[:6])}")
    print(f"Salary      : {profile.get('expected_salary_lpa', '')} LPA")
    print(f"LinkedIn    : {profile.get('linkedin') or 'MISSING'}")
    print(f"GitHub      : {profile.get('github') or 'MISSING (create one for credibility)'}")
    print(f"Skills      : {sum(len(v) for v in (profile.get('skills') or {}).values())} listed")
    print(f"Experience blocks: {len(profile.get('experience') or [])}")
    missing = []
    if not profile.get("linkedin"):
        missing.append("LinkedIn URL")
    if not profile.get("github"):
        missing.append("GitHub URL")
    if not profile.get("experience"):
        missing.append("experience blocks")
    if missing:
        print(f"\nProfile gaps: {', '.join(missing)}")
    else:
        print("\nProfile looks complete.")


def cmd_doctor(args, config, profile, db) -> None:
    import importlib.util
    import os

    print("Job Agent doctor")
    print("=" * 50)
    print(f"Python      : {sys.version.split()[0]}")
    for package in ["requests", "bs4", "docx", "reportlab", "jinja2", "openpyxl"]:
        ok = importlib.util.find_spec(package) is not None
        print(f"{package:<12}: {'OK' if ok else 'MISSING'}")
    print(f"Profile     : {'OK' if profile else 'MISSING'}")
    print(f"Jobs in DB  : {db.stats()['total_jobs']}")
    print(f"Adzuna key  : {'set' if os.environ.get('ADZUNA_APP_ID') else 'not set (optional)'}")
    print(f"Jooble key  : {'set' if os.environ.get('JOOBLE_API_KEY') else 'not set (optional)'}")
    print(f"Playwright  : {'installed' if importlib.util.find_spec('playwright') else 'not installed (optional)'}")
    print(f"Dashboard   : {'built' if (BASE_DIR / 'dashboard' / 'index.html').exists() else 'not built'}")


def cmd_prune(args, config, profile, db) -> None:
    removed = db.prune_old(days=args.days)
    print(f"Removed {removed} old, untracked jobs.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="job-agent",
        description="Search, match, tailor, apply, and track DevOps jobs.",
    )
    parser.add_argument("--profile", default=str(BASE_DIR / "profile" / "profile.json"))
    parser.add_argument("--config", default=str(BASE_DIR / "config.json"))
    parser.add_argument("--db", default=str(BASE_DIR / "data" / "jobs.db"))

    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("search", help="Collect jobs from all enabled sources")
    p.add_argument("--days", type=int, default=None, help="Max posting age (default: config)")
    p.add_argument("--source", type=str, default=None, help="Comma-separated source names")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("match", help="Score all jobs against the profile")
    p.set_defaults(func=cmd_match)

    p = sub.add_parser("tailor", help="Generate resumes, cover letters, and packs")
    p.add_argument("--job", type=int, default=None)
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--min-score", type=int, default=55)
    p.set_defaults(func=cmd_tailor)

    p = sub.add_parser("pipeline", help="Search + match + tailor + dashboard")
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--top", type=int, default=8)
    p.add_argument("--min-score", type=int, default=55)
    p.add_argument("--source", type=str, default=None)
    p.add_argument("--seed", action="store_true", help="Import the committed baseline into a fresh DB")
    p.add_argument("--no-tailor", action="store_true")
    p.add_argument("--no-dashboard", action="store_true")
    p.set_defaults(func=cmd_pipeline)

    p = sub.add_parser("list", help="List scored jobs")
    p.add_argument("--min-score", type=int, default=0)
    p.add_argument("--status", type=str, default=None)
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--search", type=str, default=None)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser(
        "mark",
        help="Update application status",
        usage="%(prog)s [--fingerprint FINGERPRINT] (JOB_ID STATUS | STATUS)",
        description=(
            "Examples:\n"
            "  python run.py mark 22 applied\n"
            "  python run.py mark --fingerprint <fingerprint> applied"
        ),
    )
    p.add_argument("target", nargs="+", metavar="ARG")
    p.add_argument("--fingerprint", type=str, default=None, help="Track a baseline job by fingerprint")
    p.add_argument("--notes", type=str, default=None)
    p.add_argument("--follow-up", type=int, default=7, help="Follow-up in N days (applied)")
    p.set_defaults(func=cmd_mark)

    p = sub.add_parser("sync", help="Publish tracking and the job baseline, then rebuild the dashboard")
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("seed", help="Write the public baseline snapshot from the current database")
    p.set_defaults(func=cmd_seed)

    p = sub.add_parser(
        "track-issue",
        help="Internal: apply a tracking update from a GitHub issue",
    )
    p.add_argument("--body", type=str, default=None)
    p.set_defaults(func=cmd_track_issue)

    p = sub.add_parser("stats", help="Show pipeline statistics")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("followups", help="Show applications due for follow-up")
    p.add_argument("--days", type=int, default=7)
    p.set_defaults(func=cmd_followups)

    p = sub.add_parser("links", help="Print LinkedIn/Naukri/Foundit search links")
    p.set_defaults(func=cmd_links)

    p = sub.add_parser("apply", help="Assisted apply: prefill, review, submit manually")
    p.add_argument("--job", type=int, required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--headless", action="store_true")
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("interview", help="Generate interview prep for a job")
    p.add_argument("--job", type=int, required=True)
    p.set_defaults(func=cmd_interview)

    p = sub.add_parser("dashboard", help="Build the static dashboard")
    p.set_defaults(func=cmd_dashboard)

    p = sub.add_parser("serve", help="Build and serve the dashboard locally")
    p.add_argument("--port", type=int, default=8787)
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("profile", help="Show profile completeness")
    p.set_defaults(func=cmd_profile)

    p = sub.add_parser("doctor", help="Check dependencies and configuration")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("prune", help="Delete old untracked jobs")
    p.add_argument("--days", type=int, default=45)
    p.set_defaults(func=cmd_prune)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    profile = load_json(args.profile, {})
    config = load_json(args.config, {})
    if not profile:
        raise SystemExit(f"Profile not found: {args.profile}")
    if not config:
        raise SystemExit(f"Config not found: {args.config}")

    db = DB(args.db)
    try:
        args.func(args, config, profile, db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
