"""Job matching agent: score postings against the candidate profile."""
from __future__ import annotations

import re
from typing import Any

from ..db import DB
from ..utils import age_days, clean, contains_any, extract_years

# Skill name -> phrases that count as a match in a job description.
SKILL_ALIASES: dict[str, list[str]] = {
    "azure": ["azure"],
    "kubernetes": ["kubernetes", "k8s"],
    "aks": ["aks", "azure kubernetes service"],
    "docker": ["docker", "container"],
    "terraform": ["terraform"],
    "azure pipelines": ["azure pipelines", "azure devops", "azure yaml"],
    "cicd": ["ci/cd", "cicd", "ci-cd", "continuous integration", "continuous delivery"],
    "python": ["python"],
    "linux": ["linux", "rhel", "ubuntu", "unix"],
    "ansible": ["ansible"],
    "git": ["git ", "git,", "git.", "gitlab", "github"],
    "github": ["github"],
    "azure repos": ["azure repos", "azure devops repos"],
    "azure monitor": ["azure monitor"],
    "log analytics": ["log analytics"],
    "application insights": ["application insights"],
    "powershell": ["powershell"],
    "bash": ["bash", "shell scripting"],
    "servicenow": ["servicenow"],
    "gcp": ["gcp", "google cloud"],
    "aws": ["aws", "amazon web services"],
    "bicep": ["bicep"],
    "arm": ["arm template", "arm templates"],
    "ingress": ["ingress"],
    "application gateway": ["application gateway"],
    "rhel": ["rhel", "red hat enterprise linux"],
    "ubuntu": ["ubuntu"],
    "aiops": ["aiops"],
    "azure openai": ["azure openai"],
    "prompt engineering": ["prompt engineering"],
}

TITLE_PATTERNS: list[tuple[str, int]] = [
    (r"\bdevops\b|\bdev ops\b", 35),
    (r"\bsite reliability\b|\bsre\b", 32),
    (r"\bplatform engineer(ing)?\b", 30),
    (r"\bcloud (devops|engineer|infrastructure)\b", 28),
    (r"\binfrastructure engineer\b", 26),
    (r"\bkubernetes\b|\bk8s\b", 24),
    (r"\bbuild (and )?release\b|\brelease engineer\b", 23),
    (r"\bautomation engineer\b", 21),
    (r"\bobservability\b", 20),
    (r"\baiops\b|\bllmops\b", 20),
    (r"\bsystems engineer\b|\blinux (administrator|engineer)\b", 15),
    (r"\bsoftware engineer\b", 10),
]

SENIOR_BAD = ["staff", "principal", "manager", "director", "head of", "architect", "lead engineer", "engineering lead"]
SENIOR_GOOD = ["senior", "sr.", "sr "]
JUNIOR = ["junior", "jr.", "entry level", "graduate", "intern", "fresher", "trainee"]

NEGATIVE = {
    "security clearance": 18,
    "clearance required": 18,
    "citizenship required": 15,
    "must be a us person": 15,
    "10+ years": 12,
    "12+ years": 15,
    "15+ years": 20,
}


def _title_score(title: str) -> tuple[int, str]:
    low = title.lower()
    for pattern, score in TITLE_PATTERNS:
        if re.search(pattern, low):
            return score, f"Title match: {title.strip()}"
    return 0, ""


def _skill_score(text: str, profile: dict[str, Any]) -> tuple[int, list[str], list[str]]:
    weights = profile.get("skill_weights", {})
    matched: list[str] = []
    missing_from_profile: list[str] = []
    total = 0

    for skill, weight in weights.items():
        aliases = SKILL_ALIASES.get(skill, [skill])
        if contains_any(text, aliases):
            matched.append(skill)
            total += int(weight)

    # 45 weighted points ~= full marks; cap at 30.
    score = min(30, round(total * 0.65))
    return score, matched, missing_from_profile


def _seniority_score(title: str, description: str) -> tuple[int, str]:
    low_title = title.lower()
    low_desc = description.lower()

    min_years, max_years = extract_years(low_title)
    if min_years is None:
        # Look at the first part of the description, where requirements live.
        min_years, max_years = extract_years(low_desc[:4000])

    score = 11
    note = "Experience level not specified"
    if min_years is not None:
        if min_years <= 2:
            score, note = 14, f"Early-career range ({min_years}+ yrs)"
        elif min_years <= 4:
            score, note = 15, f"Experience fit ({min_years}-{max_years or min_years + 2} yrs)"
        elif min_years <= 6:
            score, note = 9, f"Slight stretch ({min_years}+ yrs required)"
        else:
            score, note = 2, f"Senior stretch ({min_years}+ yrs required)"

    if any(x in low_title for x in SENIOR_BAD):
        score -= 18
        note = "Seniority above target (staff/principal/manager)"
    elif any(x in low_title for x in SENIOR_GOOD):
        score -= 4
        note = "Senior title - possible stretch"
    elif any(x in low_title for x in JUNIOR):
        score -= 6
        note = "Junior/entry level - below target"

    return max(0, min(15, score)), note


LOCATION_ALIASES: dict[str, list[str]] = {
    "bengaluru": ["bengaluru", "bangalore"],
    "hyderabad": ["hyderabad", "secunderabad"],
    "chennai": ["chennai", "madras"],
    "pune": ["pune"],
    "mumbai": ["mumbai", "navi mumbai", "thane"],
    "remote (india)": ["remote (india)", "remote - india", "remote, india", "remote india", "india remote"],
}

DEFAULT_PREFERRED = ["bengaluru", "hyderabad", "chennai", "pune", "mumbai", "remote (india)"]


def _location_score(location: str, profile: dict[str, Any] | None = None) -> tuple[int, str]:
    low = (location or "").lower()
    preferred = [p.lower() for p in (profile or {}).get("preferred_locations", [])] or DEFAULT_PREFERRED
    terms: list[str] = []
    for pref in preferred:
        terms.extend(LOCATION_ALIASES.get(pref, [pref]))
    if any(term in low for term in terms):
        return 12, f"Preferred location: {location}"
    if "india" in low:
        return 11, f"India-based: {location}"
    if "remote" in low:
        if any(x in low for x in ["worldwide", "global", "anywhere", "apac", "asia", "india", "emea"]):
            return 9, f"Remote-friendly: {location}"
        return 6, f"Remote (check eligibility): {location}"
    if not low:
        return 5, "Location not listed"
    return 4, f"Location: {location}"


def _recency_score(posted: str) -> tuple[int, str]:
    age = age_days(posted)
    if age is None:
        return 2, "Posting date unknown"
    if age <= 3:
        return 8, f"Posted {age}d ago"
    if age <= 7:
        return 6, f"Posted {age}d ago"
    if age <= 14:
        return 4, f"Posted {age}d ago"
    if age <= 21:
        return 2, f"Posted {age}d ago"
    return 0, f"Older posting ({age}d)"


def _missing_market_skills(text: str, profile: dict[str, Any]) -> list[str]:
    profile_text = " ".join(
        [str(v) for values in (profile.get("skills") or {}).values() for v in values]
    ).lower()
    missing = []
    for skill in profile.get("market_skills", []):
        if contains_any(text, [skill]) and skill.lower() not in profile_text:
            missing.append(skill)
    return missing[:8]


def score_job(job: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    title = clean(job.get("title", ""))
    description = clean(job.get("description", ""))
    location = clean(job.get("location", ""))
    text = f"{title} {description}".lower()

    title_score, title_reason = _title_score(title)
    skill_score, matched, _ = _skill_score(text, profile)
    seniority_score, seniority_reason = _seniority_score(title, description)
    location_score, location_reason = _location_score(location, profile)
    recency_score, recency_reason = _recency_score(job.get("posted_date", ""))

    penalty = 0
    penalty_reason = ""
    for phrase, points in NEGATIVE.items():
        if phrase in text:
            penalty += points
            penalty_reason = f"Requirement mismatch: {phrase}"
            break

    total = title_score + skill_score + seniority_score + location_score + recency_score - penalty
    total = max(0, min(100, total))

    reasons = [r for r in [title_reason, seniority_reason, location_reason, recency_reason] if r]
    if matched:
        shown = ", ".join(matched[:8])
        reasons.insert(1, f"{len(matched)} core skills matched: {shown}")
    if penalty_reason:
        reasons.append(penalty_reason)

    missing = _missing_market_skills(text, profile)

    return {
        "score": total,
        "reasons": reasons,
        "missing": missing,
        "breakdown": {
            "title": title_score,
            "skills": skill_score,
            "seniority": seniority_score,
            "location": location_score,
            "recency": recency_score,
            "penalty": penalty,
        },
    }


def run(
    db: DB,
    profile: dict[str, Any],
    config: dict[str, Any],
    log=print,
) -> dict[str, Any]:
    jobs = db.list_jobs(include_inactive=True)
    log(f"Scoring {len(jobs)} jobs...")
    distribution = {"90+": 0, "75-89": 0, "60-74": 0, "45-59": 0, "<45": 0}

    for job in jobs:
        result = score_job(job, profile)
        db.update_score(job["id"], result["score"], result["reasons"], result["missing"])
        s = result["score"]
        if s >= 90:
            distribution["90+"] += 1
        elif s >= 75:
            distribution["75-89"] += 1
        elif s >= 60:
            distribution["60-74"] += 1
        elif s >= 45:
            distribution["45-59"] += 1
        else:
            distribution["<45"] += 1

    log("Score distribution: " + ", ".join(f"{k}={v}" for k, v in distribution.items()))

    top = db.list_jobs(min_score=int(config.get("min_score", 45)), limit=12)
    if top:
        log("")
        log("Top matches:")
        for job in top:
            missing = f" | gaps: {', '.join(job['missing_skills'][:3])}" if job["missing_skills"] else ""
            log(
                f"  [{job['score']:3}] #{job['id']:<4} {job['title'][:58]:58} "
                f"@ {job['company'][:24]:24} | {job['location'][:28]}{missing}"
            )

    return {"scored": len(jobs), "distribution": distribution}
