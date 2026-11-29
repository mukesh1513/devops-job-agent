"""Interview preparation agent."""
from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path
from typing import Any

from ..db import DB
from ..utils import OUTPUT_DIR, ensure_dir, slugify, truncate

QUESTIONS = {
    "azure": [
        "Walk me through a multi-stage Azure Pipeline you built. What triggers it, where are approvals, and how do you roll back?",
        "How do you manage secrets and variables across Dev, UAT, and Production in Azure Pipelines?",
        "What is the difference between a deployment job and a regular job in Azure Pipelines?",
        "How do you troubleshoot a pipeline that works on a Microsoft-hosted agent but fails on a self-hosted agent?",
    ],
    "kubernetes": [
        "A pod is in CrashLoopBackOff in AKS. Walk me through your debugging steps.",
        "How do Ingress, Application Gateway, and a Service work together in AKS?",
        "How do readiness and liveness probes differ, and what happens when each fails?",
        "How would you scale a workload and control cost in AKS?",
        "Explain how you would isolate namespaces and control access for multiple teams.",
    ],
    "terraform": [
        "How do you structure Terraform for multiple environments? Modules, workspaces, or separate state?",
        "What is Terraform state drift, how do you detect it, and how do you fix it safely?",
        "How do you review a terraform plan before applying it to production?",
        "How do you keep secrets out of Terraform code and state?",
    ],
    "docker": [
        "How do you write a small, secure Docker image? What does a multi-stage build buy you?",
        "How do you troubleshoot a container that exits immediately?",
        "What is the difference between an image layer and a container layer?",
    ],
    "cicd": [
        "How do you design a release process with quality gates, approvals, and rollback?",
        "How do you handle database migrations in a CI/CD pipeline?",
        "What branching strategy do you prefer for a team of 10 engineers, and why?",
    ],
    "observability": [
        "What signals would you instrument for a new service, and which alerts would you create first?",
        "How do you reduce alert noise without hiding real incidents?",
        "Walk me through an incident you detected, mitigated, and prevented from recurring.",
        "What is the difference between an SLI, SLO, and error budget?",
    ],
    "linux": [
        "A Linux server is at 100% CPU. How do you find the cause?",
        "How do you troubleshoot a full disk on a production server?",
        "How do you apply security patches with minimal downtime?",
    ],
    "aiops": [
        "How did you use Azure OpenAI for event correlation, and how did you measure whether it helped?",
        "How do you prevent an LLM from producing false or unsafe operational recommendations?",
        "What data would you feed an AIOps platform, and how would you handle noisy alerts?",
    ],
    "behavioral": [
        "Tell me about a production incident you owned end to end.",
        "Tell me about a time you disagreed with a developer or architect. How did you resolve it?",
        "Describe a time you had to learn a tool quickly to deliver a project.",
        "How do you prioritize when multiple production issues are open at once?",
        "Why are you looking to leave your current role?",
    ],
}

TOPIC_PATTERNS = {
    "azure": r"azure|azure pipelines|azure devops",
    "kubernetes": r"kubernetes|aks|k8s|ingress|helm",
    "terraform": r"terraform|infrastructure as code|iac",
    "docker": r"docker|container",
    "cicd": r"ci/cd|cicd|pipeline|release|deployment",
    "observability": r"monitor|observability|log analytics|application insights|prometheus|grafana|sre",
    "linux": r"linux|rhel|ubuntu|unix",
    "aiops": r"aiops|azure openai|llm|prompt|ai ",
    "behavioral": r"",
}


def _job_folder(job: dict[str, Any]) -> Path:
    if job.get("pack_path"):
        return Path(job["pack_path"]).parent
    name = f"{job['id']:04d}_{slugify(job.get('company', 'company'), 24)}_{slugify(job.get('title', 'role'), 32)}"
    return ensure_dir(OUTPUT_DIR / "applications" / name)


def _detected_topics(text: str) -> list[str]:
    found = []
    for topic, pattern in TOPIC_PATTERNS.items():
        if topic == "behavioral" or re.search(pattern, text, re.IGNORECASE):
            found.append(topic)
    return found


def _parse_month(value: str) -> _dt.date | None:
    text = (value or "").strip()
    for fmt in ("%b %Y", "%B %Y", "%m/%Y", "%Y-%m"):
        try:
            return _dt.datetime.strptime(text, fmt).date().replace(day=1)
        except ValueError:
            continue
    return None


def _employment_gaps(profile: dict[str, Any]) -> list[tuple[_dt.date, _dt.date, int]]:
    """Return gaps of six months or more between consecutive roles."""
    periods: list[tuple[_dt.date, _dt.date]] = []
    for role in profile.get("experience", []):
        start = _parse_month(role.get("start", ""))
        end_text = (role.get("end", "") or "").strip().lower()
        end = (
            _dt.date.today().replace(day=1)
            if end_text in {"present", "current", "now"}
            else _parse_month(role.get("end", ""))
        )
        if start and end:
            periods.append((start, end))

    periods.sort()
    gaps = []
    for index in range(1, len(periods)):
        previous_end = periods[index - 1][1]
        next_start = periods[index][0]
        months = (next_start.year - previous_end.year) * 12 + (next_start.month - previous_end.month) - 1
        if months >= 6:
            gaps.append((previous_end, next_start, months))
    return gaps


def build_prep(job: dict[str, Any], profile: dict[str, Any]) -> str:
    text = f"{job.get('title', '')} {job.get('description', '')}"
    topics = _detected_topics(text)
    # Keep the most job-relevant technical topics first, then behavioral.
    ordered = [t for t in ["azure", "kubernetes", "terraform", "cicd", "observability", "docker", "linux", "aiops"] if t in topics]
    ordered.append("behavioral")

    lines = [
        f"# Interview Prep - {job.get('company')} / {job.get('title')}",
        "",
        f"**Match score:** {job.get('score')}/100  ",
        f"**Location:** {job.get('location') or 'Not listed'}  ",
        f"**Job link:** {job.get('url')}",
        "",
        "## Role snapshot",
        truncate(job.get("description", "") or "No description captured.", 1200),
        "",
        "## Likely interview focus",
    ]
    for topic in ordered:
        lines.append(f"- {topic.title()}")

    lines += ["", "## Technical questions"]
    for topic in ordered:
        if topic == "behavioral":
            continue
        lines.append(f"### {topic.title()}")
        for q in QUESTIONS[topic]:
            lines.append(f"1. {q}")
        lines.append("")

    lines += [
        "## STAR stories to prepare",
        "Use these real examples from your resume. Write the numbers only if you can defend them.",
        "",
        "1. **CI/CD ownership** - Situation: multi-stage releases across Dev/UAT/Prod. Task: standardize and gate deployments. "
        "Action: Azure Pipelines YAML, approval gates, branch policies. Result: faster, more repeatable releases.",
        "2. **AKS deployment** - Situation: containerized app needs reliable ingress and routing. Task: deploy on AKS. "
        "Action: Docker, AKS, Application Gateway, Ingress. Result: stable traffic routing and service discovery.",
        "3. **Production incident** - Situation: production issue with customer impact. Task: restore service and find root cause. "
        "Action: Azure Monitor/Log Analytics/Application Insights, RCA, runbook. Result: service restored and recurrence reduced.",
        "4. **Automation** - Situation: repetitive manual work and deployment errors. Task: automate. "
        "Action: Python/Bash/PowerShell, Terraform, Ansible. Result: less manual effort and fewer errors.",
        "5. **AIOps/LLM** - Situation: noisy event streams. Task: improve correlation. "
        "Action: Azure OpenAI, prompt engineering, fine-tuning, ServiceNow integration. Result: better signal quality.",
        "",
        "## Gaps to address honestly",
    ]
    missing = job.get("missing_skills") or []
    if missing:
        for skill in missing[:6]:
            lines.append(
                f"- **{skill}** - You have adjacent experience, not production ownership. "
                f"Say: \"I have not run {skill} in production, but I have worked with the underlying concepts "
                f"and can ramp up quickly. Here is how I would learn it in the first two weeks...\""
            )
    else:
        lines.append("- No major keyword gaps detected. Focus on depth and incident stories.")

    gaps = _employment_gaps(profile)
    if gaps:
        lines += ["", "## Employment gap check"]
        for previous_end, next_start, months in gaps:
            lines.append(
                f"- **{previous_end:%b %Y} to {next_start:%b %Y} (~{months} months)** - "
                "expect the question. Prepare one truthful sentence about what you were doing "
                "(study, certification, family responsibility, or job search), then redirect to "
                "what you completed and how it made you a stronger engineer. Do not invent an "
                "employer or claim work you did not do."
            )
        lines.append(
            "- Rehearse it once out loud. Keep it under 30 seconds and do not apologise repeatedly."
        )

    lines += [
        "",
        "## Questions to ask the interviewer",
        "- What does the on-call rotation look like, and who owns production incidents?",
        "- Which parts of the platform are Azure-native versus multi-cloud today?",
        "- What are the biggest reliability or delivery bottlenecks the team wants to fix this quarter?",
        "- How do you measure success for this role in the first 90 days?",
        "- What is the deployment frequency and change-failure rate today?",
        "",
        "## 7-day prep plan",
        "1. Day 1: Re-read the JD; write a 90-second intro and the 5 STAR stories above.",
        "2. Day 2: Azure Pipelines - triggers, stages, approvals, variable groups, rollback.",
        "3. Day 3: AKS - ingress, probes, HPA, networking, CrashLoopBackOff debugging.",
        "4. Day 4: Terraform - state, modules, drift, plan review, secrets.",
        "5. Day 5: Observability - SLI/SLO, alert design, incident RCA.",
        "6. Day 6: Mock interview with a friend; record yourself; tighten the stories.",
        "7. Day 7: Review gaps and prepare two thoughtful questions for the interviewer.",
        "",
        f"Prepared for {profile.get('name', 'candidate')}.",
    ]
    return "\n".join(lines)


def run(db: DB, profile: dict[str, Any], job_id: int, log=print) -> Path:
    job = db.get_job(job_id)
    if not job:
        raise SystemExit(f"Job #{job_id} not found")
    folder = _job_folder(job)
    path = folder / "Interview_Prep.md"
    path.write_text(build_prep(job, profile), encoding="utf-8")
    log(f"Interview prep written to {path}")
    return path
