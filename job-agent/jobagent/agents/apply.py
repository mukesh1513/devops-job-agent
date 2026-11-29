"""Assisted apply agent.

Opens the real application page, pre-fills the fields it can identify, uploads
the tailored resume, and stops before submitting. This is intentionally
human-in-the-loop: mass auto-submission violates most job-board terms and gets
accounts restricted.
"""
from __future__ import annotations

import webbrowser
from pathlib import Path
from typing import Any

from ..db import DB
from ..utils import BASE_DIR, OUTPUT_DIR, PROFILE_DIR, clean, load_json

FIELD_MAP: list[tuple[list[str], str]] = [
    (["first name", "firstname", "given name", "fname"], "first_name"),
    (["last name", "lastname", "surname", "family name", "lname"], "last_name"),
    (["full name", "your name", "candidate name"], "full_name"),
    (["email", "e-mail"], "email"),
    (["phone", "mobile", "contact number", "telephone"], "phone"),
    (["linkedin"], "linkedin"),
    (["github"], "github"),
    (["portfolio", "website"], "portfolio"),
    (["current company", "employer", "company name"], "current_company"),
    (["current title", "job title", "designation"], "current_title"),
    (["current city", "city", "location"], "current_city"),
    (["notice period", "notice"], "notice_period"),
    (["expected ctc", "expected salary", "salary expectation", "compensation"], "expected_ctc"),
]


def _print_checklist(job: dict[str, Any], answers: dict[str, Any]) -> None:
    print("\nApplication checklist")
    print("=" * 60)
    print(f"  Company : {job.get('company')}")
    print(f"  Role    : {job.get('title')}")
    print(f"  Link    : {job.get('url')}")
    print(f"  Resume  : {job.get('resume_path') or 'Run `python run.py tailor --job ID` first'}")
    print(f"  Cover   : {job.get('cover_path') or '(not generated)'}")
    print("\n  Answers:")
    for key in [
        "full_name", "email", "phone", "current_company", "total_experience_years",
        "notice_period", "expected_ctc", "current_city", "relocation", "linkedin",
    ]:
        print(f"    {key:<26} {answers.get(key, '')}")
    print("\n  The browser will open the real posting. Fill anything it misses,")
    print("  review the resume, and click Submit yourself. The agent will not submit.")


def _label_text(element) -> str:
    try:
        return clean(
            " ".join(
                filter(
                    None,
                    [
                        element.get_attribute("name"),
                        element.get_attribute("id"),
                        element.get_attribute("placeholder"),
                        element.get_attribute("aria-label"),
                    ],
                )
            )
        ).lower()
    except Exception:  # noqa: BLE001
        return ""


def _match_key(label: str) -> str | None:
    for phrases, key in FIELD_MAP:
        if any(p in label for p in phrases):
            return key
    return None


def _prefill(page, answers: dict[str, Any], resume_path: str) -> int:
    filled = 0
    inputs = page.locator("input, textarea, select")
    count = min(inputs.count(), 120)

    for i in range(count):
        el = inputs.nth(i)
        try:
            input_type = (el.get_attribute("type") or "text").lower()
            if input_type in {"hidden", "submit", "button", "checkbox", "radio", "password", "search"}:
                continue
            label = _label_text(el)
            key = _match_key(label)
            if not key:
                continue
            value = clean(answers.get(key, ""))
            if not value:
                continue
            if input_type == "file":
                continue
            tag = el.evaluate("e => e.tagName.toLowerCase()")
            if tag == "select":
                try:
                    el.select_option(label=value)
                except Exception:  # noqa: BLE001
                    continue
            else:
                el.fill(value, timeout=2000)
            filled += 1
        except Exception:  # noqa: BLE001
            continue

    # Upload the resume to the first file input.
    if resume_path and Path(resume_path).exists():
        files = page.locator("input[type=file]")
        if files.count():
            try:
                files.first.set_input_files(resume_path, timeout=5000)
                filled += 1
            except Exception:  # noqa: BLE001
                pass

    return filled


def run(db: DB, job_id: int, dry_run: bool = False, headless: bool = False, log=print) -> None:
    job = db.get_job(job_id)
    if not job:
        raise SystemExit(f"Job #{job_id} not found")

    answers = load_json(PROFILE_DIR / "answers.json", {}) or {}
    resume_path = job.get("resume_path") or ""
    if not resume_path:
        candidate = OUTPUT_DIR / "applications"
        matches = list(candidate.glob(f"{job_id:04d}_*/Resume_*.pdf")) if candidate.exists() else []
        resume_path = str(matches[0]) if matches else ""

    _print_checklist(job, answers)

    if dry_run:
        print("\nDry run only. Re-run without --dry-run to open the browser.")
        return

    url = job.get("url") or ""
    if not url:
        raise SystemExit("This job has no application URL.")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("\nPlaywright is not installed. Opening the posting in your default browser.")
        print("For assisted prefill:  pip install -r requirements-apply.txt  &&  python -m playwright install chromium")
        webbrowser.open(url)
        return

    profile_dir = (BASE_DIR / ".browser-profile").resolve()
    print("\nOpening browser. Log in if the site asks, then review the prefilled fields.")
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=headless,
            viewport={"width": 1440, "height": 900},
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        filled = _prefill(page, answers, resume_path)
        print(f"Prefilled {filled} field(s). Review everything, upload the cover letter if asked, then submit manually.")
        print("The browser stays open until you press Enter here.")
        try:
            input()
        except EOFError:
            page.wait_for_timeout(60000)
        context.close()
