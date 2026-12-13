"""Resume tailoring, cover letters, and application packs.

Everything is generated from verified profile content. Metrics are inserted
only when profile/metrics.json contains a real value.
"""
from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from .. import tracking
from ..db import DB
from ..utils import OUTPUT_DIR, PROFILE_DIR, clean, ensure_dir, load_json, slugify, truncate

ACCENT = "1F4E78"
GRAY = "555555"
APPLICATIONS_DIR = OUTPUT_DIR / "applications"

SKILL_ORDER = {
    "devops": [
        "CI/CD & Version Control",
        "Containers & Orchestration",
        "Infrastructure as Code & Configuration",
        "Cloud Platforms",
        "Programming & Scripting",
        "Monitoring & Observability",
        "Linux & Systems",
        "AI / LLM",
        "ITSM & Support",
        "Networking & Databases",
    ],
    "sre": [
        "Monitoring & Observability",
        "Containers & Orchestration",
        "CI/CD & Version Control",
        "Cloud Platforms",
        "Infrastructure as Code & Configuration",
        "Linux & Systems",
        "Programming & Scripting",
        "AI / LLM",
        "ITSM & Support",
        "Networking & Databases",
    ],
    "platform": [
        "Containers & Orchestration",
        "CI/CD & Version Control",
        "Infrastructure as Code & Configuration",
        "Cloud Platforms",
        "Programming & Scripting",
        "Monitoring & Observability",
        "Linux & Systems",
        "AI / LLM",
        "ITSM & Support",
        "Networking & Databases",
    ],
    "cloud": [
        "Cloud Platforms",
        "Infrastructure as Code & Configuration",
        "Containers & Orchestration",
        "CI/CD & Version Control",
        "Linux & Systems",
        "Monitoring & Observability",
        "Programming & Scripting",
        "ITSM & Support",
        "Networking & Databases",
        "AI / LLM",
    ],
}


def _summary_key(title: str) -> str:
    low = (title or "").lower()
    if "sre" in low or "site reliability" in low:
        return "sre"
    if "platform" in low:
        return "platform"
    if "cloud" in low and "devops" not in low:
        return "cloud"
    return "devops"


def _metric_suffix(bullet: dict[str, Any], metrics: dict[str, Any]) -> str:
    key = bullet.get("impact_key")
    template = bullet.get("impact_template")
    if not key or not template:
        return ""
    value = clean(metrics.get(key, ""))
    if not value:
        return ""
    try:
        return ", " + template.format(value=value)
    except (KeyError, ValueError):
        return ""


def _bullet_score(bullet: dict[str, Any], text: str) -> int:
    tags = [str(t).lower() for t in bullet.get("tags", [])]
    score = sum(3 for tag in tags if tag in text)
    # Small boost for concrete tool names in the bullet.
    score += sum(1 for tag in tags if tag in text and len(tag) > 4)
    return score


def select_bullets(
    role: dict[str, Any],
    text: str,
    metrics: dict[str, Any],
    limit: int,
    required_tags: list[str] | None = None,
) -> list[str]:
    bullets = role.get("bullets", [])
    scored = []
    for index, bullet in enumerate(bullets):
        scored.append((_bullet_score(bullet, text), index, bullet))
    scored.sort(key=lambda x: (-x[0], x[1]))

    selected = scored[:limit]

    # Guarantee coverage of the core DevOps themes instead of only the
    # highest keyword overlap.
    if required_tags:
        for tag in required_tags:
            if any(tag in [str(t).lower() for t in item[2].get("tags", [])] for item in selected):
                continue
            candidate = next(
                (item for item in scored if tag in [str(t).lower() for t in item[2].get("tags", [])]),
                None,
            )
            if candidate and candidate not in selected:
                if len(selected) >= limit:
                    selected[-1] = candidate
                else:
                    selected.append(candidate)

    # Keep chronological order within the role.
    selected.sort(key=lambda x: x[1])

    out = []
    for _, _, bullet in selected:
        out.append(clean(bullet.get("text", "")) + _metric_suffix(bullet, metrics))
    return out


def _compact_skills(profile: dict[str, Any], categories: list[str]) -> list[tuple[str, list[str]]]:
    """Merge related categories so a 3-year resume stays on one page."""
    skills = profile.get("skills", {})
    merged: list[tuple[str, list[str]]] = []

    cloud = list(skills.get("Infrastructure as Code & Configuration", [])) + list(
        skills.get("Cloud Platforms", [])
    )
    linux = (
        list(skills.get("Linux & Systems", []))
        + list(skills.get("ITSM & Support", []))
        + list(skills.get("Networking & Databases", []))
    )

    for category in categories:
        if category in ("Infrastructure as Code & Configuration", "Cloud Platforms"):
            if cloud and not any(name == "Cloud & IaC" for name, _ in merged):
                merged.append(("Cloud & IaC", cloud[:10]))
            continue
        if category in ("Linux & Systems", "ITSM & Support", "Networking & Databases"):
            if linux and not any(name == "Linux, ITSM & Networking" for name, _ in merged):
                merged.append(("Linux, ITSM & Networking", linux[:11]))
            continue
        values = skills.get(category, [])
        if values:
            merged.append((category, values[:9]))

    return merged


def build_resume_data(
    profile: dict[str, Any],
    metrics: dict[str, Any],
    job: dict[str, Any],
) -> dict[str, Any]:
    title = job.get("title", "")
    description = job.get("description", "")
    text = f"{title} {description}".lower()
    key = _summary_key(title)

    summary = profile.get("summary_variants", {}).get(key) or profile.get("summary_variants", {}).get("devops", "")

    categories = SKILL_ORDER.get(key, SKILL_ORDER["devops"])
    skills = _compact_skills(profile, categories)

    experience = []
    for index, role in enumerate(profile.get("experience", [])):
        limit = 5 if index == 0 else 3 if index == 1 else 2
        required = ["cicd", "kubernetes", "terraform", "monitoring", "aiops"] if index == 0 else []
        bullets = select_bullets(role, text, metrics, limit, required_tags=required)
        if not bullets:
            continue
        experience.append(
            {
                "company": role.get("company", ""),
                "title": role.get("title", ""),
                "start": role.get("start", ""),
                "end": role.get("end", ""),
                "location": role.get("location", ""),
                "bullets": bullets,
            }
        )

    education = profile.get("education") or {}
    if isinstance(education, str):
        education = {"degree": education}

    contact = [profile.get("email", ""), profile.get("phone", ""), profile.get("linkedin", "")]
    contact = [c for c in contact if c]
    contact.append(profile.get("location", ""))

    return {
        "name": profile.get("name", ""),
        "headline": profile.get("headline", ""),
        "contact": " | ".join(contact),
        "summary": summary,
        "skills": skills,
        "experience": experience,
        "certifications": _compact_certifications(profile.get("certifications", [])),
        "education": education,
        "languages": profile.get("languages", []),
        "job_title": title,
        "company": job.get("company", ""),
    }


def _compact_certifications(certs: list[str]) -> list[str]:
    gcp = [c for c in certs if c.lower().startswith("google cloud certified")]
    other = [c for c in certs if c not in gcp]
    out = []
    if gcp:
        names = [re.sub(r"(?i)^google cloud certified\s*[-–]\s*", "", c) for c in gcp]
        out.append("Google Cloud Certified - " + "; ".join(names))
    out.extend(other)
    return out


# --------------------------------------------------------------------------- DOCX
def _set_cell_border(paragraph, color: str = "B7C4D1", size: str = "6") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), size)
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    p_pr.append(borders)


def _docx_section(doc: Document, title: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(title.upper())
    run.bold = True
    run.font.size = Pt(9.6)
    run.font.color.rgb = RGBColor.from_string(ACCENT)
    _set_cell_border(p)


def _docx_bullet(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(0.5)
    p.paragraph_format.left_indent = Inches(0.22)
    p.paragraph_format.first_line_indent = Inches(-0.14)
    run = p.add_run(text)
    run.font.size = Pt(8.7)


def write_resume_docx(data: dict[str, Any], path: Path) -> None:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.35)
    section.bottom_margin = Inches(0.35)
    section.left_margin = Inches(0.5)
    section.right_margin = Inches(0.5)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(8.9)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    normal.paragraph_format.space_after = Pt(1)
    normal.paragraph_format.line_spacing = 1.0

    name = doc.add_paragraph()
    name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    name.paragraph_format.space_after = Pt(0)
    run = name.add_run(data["name"])
    run.bold = True
    run.font.size = Pt(18)
    run.font.color.rgb = RGBColor.from_string(ACCENT)

    headline = doc.add_paragraph()
    headline.alignment = WD_ALIGN_PARAGRAPH.CENTER
    headline.paragraph_format.space_after = Pt(0)
    run = headline.add_run(data["headline"])
    run.font.size = Pt(9.0)
    run.font.color.rgb = RGBColor.from_string(GRAY)

    contact = doc.add_paragraph()
    contact.alignment = WD_ALIGN_PARAGRAPH.CENTER
    contact.paragraph_format.space_after = Pt(2)
    run = contact.add_run(data["contact"])
    run.font.size = Pt(7.9)
    run.font.color.rgb = RGBColor.from_string("333333")

    _docx_section(doc, "Professional Summary")
    p = doc.add_paragraph(data["summary"])
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(1)
    for run in p.runs:
        run.font.size = Pt(8.9)

    _docx_section(doc, "Technical Skills")
    for category, values in data["skills"]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.left_indent = Inches(0.0)
        label = p.add_run(f"{category}: ")
        label.bold = True
        label.font.size = Pt(8.6)
        body = p.add_run(", ".join(values))
        body.font.size = Pt(8.6)

    _docx_section(doc, "Professional Experience")
    for role in data["experience"]:
        header = doc.add_paragraph()
        header.paragraph_format.space_before = Pt(3)
        header.paragraph_format.space_after = Pt(0)
        company = header.add_run(role["company"])
        company.bold = True
        company.font.size = Pt(9.4)
        sep = header.add_run("  |  ")
        sep.font.size = Pt(8.5)
        sep.font.color.rgb = RGBColor.from_string(GRAY)
        title_run = header.add_run(role["title"])
        title_run.bold = True
        title_run.font.size = Pt(9.0)
        title_run.font.color.rgb = RGBColor.from_string(ACCENT)

        meta = doc.add_paragraph()
        meta.paragraph_format.space_after = Pt(1)
        dates = f"{role['start']} - {role['end']}"
        meta_text = " | ".join(x for x in [dates, role.get("location", "")] if x)
        run = meta.add_run(meta_text)
        run.italic = True
        run.font.size = Pt(8.0)
        run.font.color.rgb = RGBColor.from_string(GRAY)

        for bullet in role["bullets"]:
            _docx_bullet(doc, bullet)

    _docx_section(doc, "Certifications")
    for cert in data["certifications"]:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.left_indent = Inches(0.22)
        p.paragraph_format.first_line_indent = Inches(-0.14)
        run = p.add_run(cert)
        run.font.size = Pt(8.7)

    _docx_section(doc, "Education")
    edu = data["education"]
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(edu.get("degree", ""))
    run.bold = True
    run.font.size = Pt(8.9)
    if edu.get("institution"):
        p.add_run(f" | {edu['institution']}").font.size = Pt(8.7)
    details = " | ".join(x for x in [edu.get("year", ""), edu.get("score", "")] if x)
    if details:
        meta = doc.add_paragraph(details)
        meta.paragraph_format.space_after = Pt(0)
        for r in meta.runs:
            r.font.size = Pt(8.2)
            r.font.color.rgb = RGBColor.from_string(GRAY)

    if data["languages"]:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(0)
        label = p.add_run("Languages: ")
        label.bold = True
        label.font.size = Pt(8.6)
        body = p.add_run(", ".join(data["languages"]))
        body.font.size = Pt(8.6)

    # Footer
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run(f"{data['name']} | DevOps Engineer")
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor.from_string("888888")

    doc.save(str(path))


# ---------------------------------------------------------------------------- PDF
def _pdf_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "name": ParagraphStyle(
            "Name", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=16.5,
            leading=19, alignment=TA_CENTER, textColor=colors.HexColor("#" + ACCENT),
            spaceAfter=1,
        ),
        "headline": ParagraphStyle(
            "Headline", parent=base["Normal"], fontName="Helvetica", fontSize=8.8,
            leading=10.4, alignment=TA_CENTER, textColor=colors.HexColor("#" + GRAY),
            spaceAfter=0,
        ),
        "contact": ParagraphStyle(
            "Contact", parent=base["Normal"], fontName="Helvetica", fontSize=7.6,
            leading=9.4, alignment=TA_CENTER, spaceAfter=3,
        ),
        "section": ParagraphStyle(
            "Section", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=9.0,
            leading=10.5, textColor=colors.HexColor("#" + ACCENT), spaceBefore=4.5,
            spaceAfter=0,
        ),
        "body": ParagraphStyle(
            "Body", parent=base["Normal"], fontName="Helvetica", fontSize=8.25,
            leading=10.1, alignment=TA_JUSTIFY, spaceAfter=1,
        ),
        "bullet": ParagraphStyle(
            "Bullet", parent=base["Normal"], fontName="Helvetica", fontSize=8.15,
            leading=9.8, leftIndent=9, firstLineIndent=-7, spaceAfter=0.6,
        ),
        "role": ParagraphStyle(
            "Role", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8.8,
            leading=10.4, spaceBefore=3, spaceAfter=0,
        ),
        "meta": ParagraphStyle(
            "Meta", parent=base["Normal"], fontName="Helvetica-Oblique", fontSize=7.5,
            leading=9, textColor=colors.HexColor("#" + GRAY), spaceAfter=1,
        ),
        "small": ParagraphStyle(
            "Small", parent=base["Normal"], fontName="Helvetica", fontSize=7.8,
            leading=9.5, spaceAfter=0.8,
        ),
    }


def _pdf_footer(canvas, doc, name: str) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#888888"))
    canvas.drawString(0.6 * inch, 0.32 * inch, name)
    canvas.drawRightString(A4[0] - 0.6 * inch, 0.32 * inch, f"Page {doc.page}")
    canvas.restoreState()


def _pdf_section(title: str, styles: dict[str, ParagraphStyle]) -> list[Any]:
    return [
        Paragraph(title.upper(), styles["section"]),
        HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#B7C4D1"), spaceBefore=0, spaceAfter=3),
    ]


def write_resume_pdf(data: dict[str, Any], path: Path) -> None:
    styles = _pdf_styles()
    doc = SimpleDocTemplate(
        str(path), pagesize=A4,
        leftMargin=0.5 * inch, rightMargin=0.5 * inch,
        topMargin=0.36 * inch, bottomMargin=0.42 * inch,
        title=f"{data['name']} - Resume", author=data["name"],
    )
    story: list[Any] = [
        Paragraph(xml_escape(data["name"]), styles["name"]),
        Paragraph(xml_escape(data["headline"]), styles["headline"]),
        Paragraph(xml_escape(data["contact"]), styles["contact"]),
    ]

    story += _pdf_section("Professional Summary", styles)
    story.append(Paragraph(xml_escape(data["summary"]), styles["body"]))

    story += _pdf_section("Technical Skills", styles)
    for category, values in data["skills"]:
        text = f"<b>{xml_escape(category)}:</b> {xml_escape(', '.join(values))}"
        story.append(Paragraph(text, styles["small"]))

    story += _pdf_section("Professional Experience", styles)
    for role in data["experience"]:
        head = (
            f"{xml_escape(role['company'])} &nbsp;|&nbsp; "
            f"<font color='#{ACCENT}'>{xml_escape(role['title'])}</font>"
        )
        meta = " | ".join(x for x in [f"{role['start']} - {role['end']}", role.get("location", "")] if x)
        block = [Paragraph(head, styles["role"]), Paragraph(xml_escape(meta), styles["meta"])]
        for bullet in role["bullets"]:
            block.append(Paragraph("• " + xml_escape(bullet), styles["bullet"]))
        story.append(KeepTogether(block))

    story += _pdf_section("Certifications", styles)
    for cert in data["certifications"]:
        story.append(Paragraph("• " + xml_escape(cert), styles["bullet"]))

    story += _pdf_section("Education", styles)
    edu = data["education"]
    edu_line = f"<b>{xml_escape(edu.get('degree', ''))}</b>"
    if edu.get("institution"):
        edu_line += f" | {xml_escape(edu['institution'])}"
    story.append(Paragraph(edu_line, styles["small"]))
    details = " | ".join(x for x in [edu.get("year", ""), edu.get("score", "")] if x)
    if details:
        story.append(Paragraph(xml_escape(details), styles["meta"]))

    if data["languages"]:
        story.append(
            Paragraph(
                "<b>Languages:</b> " + xml_escape(", ".join(data["languages"])),
                styles["small"],
            )
        )

    doc.build(
        story,
        onFirstPage=lambda c, d: _pdf_footer(c, d, data["name"]),
        onLaterPages=lambda c, d: _pdf_footer(c, d, data["name"]),
    )


# ------------------------------------------------------------------- cover letter
def build_cover_letter_text(
    profile: dict[str, Any],
    job: dict[str, Any],
    metrics: dict[str, Any],
) -> str:
    company = clean(job.get("company", "your team"))
    title = clean(job.get("title", "DevOps Engineer"))
    description = (job.get("description") or "").lower()

    focus = []
    for skill, phrase in [
        ("azure", "Azure"),
        ("kubernetes", "Kubernetes/AKS"),
        ("terraform", "Terraform"),
        ("azure pipelines", "Azure Pipelines"),
        ("ci/cd", "CI/CD"),
        ("observability", "observability"),
        ("ansible", "Ansible"),
        ("python", "Python automation"),
    ]:
        if skill in description:
            focus.append(phrase)
    focus = focus[:4] or ["Azure", "Kubernetes/AKS", "Terraform", "CI/CD"]

    today = _dt.date.today().strftime("%d %B %Y")
    name = profile.get("name", "")
    contact = " | ".join(
        x for x in [profile.get("email", ""), profile.get("phone", ""), profile.get("linkedin", "")] if x
    )

    return f"""{name}
{contact}
{profile.get('location', '')}

{today}

Hiring Manager
{company}

Subject: Application for {title}

Dear Hiring Manager,

I am writing to apply for the {title} role at {company}. I am a DevOps Engineer with over three years of experience building CI/CD pipelines, running containerized workloads on Kubernetes/AKS, and automating Azure infrastructure with Terraform and Ansible. Your role's focus on {', '.join(focus)} aligns closely with the work I do today.

In my current role at LTIMindtree, I design and maintain multi-stage Azure Pipelines with approval gates across Dev, UAT, and Production. I deploy containerized applications to AKS, configure Application Gateway and Ingress for traffic routing, and build Python, Bash, and PowerShell automation backed by Terraform and Ansible. I also own production observability with Azure Monitor, Log Analytics, and Application Insights, lead root-cause analysis, and document runbooks so incidents are handled consistently.

I am particularly interested in {company} because the role combines platform reliability with automation at scale. I work well across development, operations, and ITSM teams, and I am comfortable taking end-to-end ownership of complex production problems. I am based in Tamil Nadu and open to relocating to Bengaluru or another mutually agreed location.

Thank you for considering my application. I would welcome the opportunity to discuss how I can contribute to your team.

Sincerely,
{name}
"""


def write_cover_docx(text: str, path: Path, name: str) -> None:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.8)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.12

    for i, block in enumerate(text.strip().split("\n\n")):
        lines = block.splitlines()
        for line in lines:
            p = doc.add_paragraph(line)
            if i == 0 and line == name:
                p.runs[0].bold = True
                p.runs[0].font.size = Pt(14)
                p.runs[0].font.color.rgb = RGBColor.from_string(ACCENT)
            elif i == 0:
                for run in p.runs:
                    run.font.size = Pt(9)
                    run.font.color.rgb = RGBColor.from_string(GRAY)
            p.paragraph_format.space_after = Pt(2)
    doc.save(str(path))


def write_cover_pdf(text: str, path: Path) -> None:
    styles = _pdf_styles()
    body = ParagraphStyle(
        "LetterBody", parent=styles["body"], fontSize=10, leading=13.5, spaceAfter=8,
    )
    doc = SimpleDocTemplate(
        str(path), pagesize=A4,
        leftMargin=0.9 * inch, rightMargin=0.9 * inch,
        topMargin=0.8 * inch, bottomMargin=0.8 * inch,
    )
    story: list[Any] = []
    for i, block in enumerate(text.strip().split("\n\n")):
        for line in block.splitlines():
            if i == 0 and line.strip():
                story.append(Paragraph(f"<b>{xml_escape(line)}</b>", body))
            elif i == 0:
                story.append(Paragraph(f"<font size='8' color='#666666'>{xml_escape(line)}</font>", body))
            else:
                story.append(Paragraph(xml_escape(line), body))
        story.append(Spacer(1, 2))
    doc.build(story)


# ------------------------------------------------------------------------- pack
def build_pack(
    profile: dict[str, Any],
    job: dict[str, Any],
    answers: dict[str, Any],
    paths: dict[str, str],
) -> str:
    reasons = job.get("score_reasons") or []
    missing = job.get("missing_skills") or []
    salary = answers.get("expected_ctc", "7.5-8 LPA")

    gap_lines = []
    for skill in missing[:6]:
        gap_lines.append(
            f"- **{skill}** - not in the resume. If asked: be honest, describe the closest related work, "
            f"and say you can ramp up. Do not claim production experience you do not have."
        )
    if not gap_lines:
        gap_lines.append("- No major keyword gaps detected.")

    return f"""# Application Pack - {job.get('company')} / {job.get('title')}

**Match score:** {job.get('score')}/100  
**Location:** {job.get('location') or 'Not listed'}  
**Posted:** {job.get('posted_date') or 'Unknown'}  
**Source:** {job.get('source')}  
**Job link:** {job.get('url')}

## Why this match
{chr(10).join('- ' + r for r in reasons) or '- No reasons recorded'}

## Keyword gaps
{chr(10).join(gap_lines)}

## Files
- Resume (DOCX): `{paths.get('resume_docx', '')}`
- Resume (PDF): `{paths.get('resume_pdf', '')}`
- Cover letter (DOCX): `{paths.get('cover_docx', '')}`
- Cover letter (PDF): `{paths.get('cover_pdf', '')}`

## Suggested form answers
- **Total experience:** {answers.get('total_experience_years', '3')} years
- **Relevant experience:** {answers.get('relevant_experience_years', '3')} years
- **Current company:** {answers.get('current_company', 'LTIMindtree')}
- **Notice period:** {answers.get('notice_period', '30 days')}
- **Expected CTC:** {salary}
- **Current CTC:** {answers.get('current_ctc', '') or 'Prefer to discuss'}
- **Relocation:** {answers.get('relocation', 'Yes')}
- **Work authorization:** {answers.get('work_authorization', 'Indian citizen')}
- **Why this company:** {answers.get('why_this_company', '')}

## Before you submit
1. Read the job description again and confirm the location/experience requirements.
2. Open the tailored resume and check every line is true.
3. Fill any metric placeholders only with real numbers.
4. Upload the PDF unless the portal explicitly asks for DOCX.
5. Do not submit through a portal that requires a login you do not control.
6. After submitting, run: `python run.py mark {job.get('id')} applied`

## Interview focus for this role
1. Walk through a multi-stage Azure Pipeline you designed (triggers, approvals, rollback).
2. How you deploy and troubleshoot a containerized app on AKS (Ingress, probes, scaling).
3. Terraform state, modules, and drift; how you review a plan.
4. A production incident you owned end to end (detection, mitigation, RCA, prevention).
5. How you would add observability for a new service (metrics, logs, traces, alerts).
"""


def build_llm_prompt(
    profile: dict[str, Any],
    job: dict[str, Any],
    resume_text: str,
) -> str:
    return f"""You are an expert DevOps recruiter and resume writer.

Rewrite the tailored resume below for this job. Rules:
- Keep every fact truthful. Do not invent employers, dates, tools, or metrics.
- Use the exact job title and the strongest 8-12 keywords from the job description.
- Lead every bullet with an action verb and include the tool and outcome.
- If a metric is unknown, keep the qualitative outcome; do not invent a number.
- Keep it to one page, ATS-safe, no tables, columns, graphics, or icons.
- Return the full resume in plain text, then a short list of changes.

JOB TITLE: {job.get('title')}
COMPANY: {job.get('company')}
LOCATION: {job.get('location')}
JOB DESCRIPTION:
{truncate(job.get('description', ''), 6000)}

CANDIDATE PROFILE:
{profile.get('summary_variants', {}).get('devops', '')}

CURRENT TAILORED RESUME:
{resume_text}
"""


# ------------------------------------------------------------------------ runner
def _resume_text(data: dict[str, Any]) -> str:
    lines = [data["name"], data["headline"], data["contact"], "", "SUMMARY", data["summary"], "", "SKILLS"]
    for category, values in data["skills"]:
        lines.append(f"{category}: {', '.join(values)}")
    lines += ["", "EXPERIENCE"]
    for role in data["experience"]:
        lines.append(f"{role['company']} | {role['title']} | {role['start']} - {role['end']}")
        lines += [f"- {b}" for b in role["bullets"]]
    lines += ["", "CERTIFICATIONS"] + [f"- {c}" for c in data["certifications"]]
    edu = data["education"]
    lines += ["", "EDUCATION", f"{edu.get('degree', '')} | {edu.get('institution', '')} | {edu.get('year', '')}"]
    return "\n".join(lines)


def run(
    db: DB,
    profile: dict[str, Any],
    config: dict[str, Any],
    job_id: int | None = None,
    top: int = 10,
    min_score: int = 55,
    log=print,
) -> list[dict[str, Any]]:
    metrics = load_json(PROFILE_DIR / "metrics.json", {}) or {}
    answers = load_json(PROFILE_DIR / "answers.json", {}) or {}
    tracked_statuses = tracking.load()

    if job_id:
        job = db.get_job(job_id)
        if not job:
            raise SystemExit(f"Job #{job_id} not found")
        jobs = [job]
    else:
        jobs = db.jobs_for_tailoring(min_score=min_score, limit=top)
        jobs = [
            job
            for job in jobs
            if (tracked_statuses.get(job.get("fingerprint", ""), {}).get("status") or "new")
            in ("new", "shortlisted")
        ]

    if not jobs:
        log("No jobs to tailor. Run search + match first, or lower --min-score.")
        return []

    results = []
    for job in jobs:
        folder_name = f"{job['id']:04d}_{slugify(job.get('company', 'company'), 24)}_{slugify(job.get('title', 'role'), 32)}"
        folder = ensure_dir(APPLICATIONS_DIR / folder_name)

        data = build_resume_data(profile, metrics, job)
        base = f"Resume_{slugify(profile.get('name', 'candidate'), 24)}_{slugify(job.get('company', ''), 20)}"

        resume_docx = folder / f"{base}.docx"
        resume_pdf = folder / f"{base}.pdf"
        cover_docx = folder / "Cover_Letter.docx"
        cover_pdf = folder / "Cover_Letter.pdf"
        pack_path = folder / "Application_Pack.md"
        prompt_path = folder / "LLM_Prompt.md"
        resume_txt = folder / "Resume.txt"

        write_resume_docx(data, resume_docx)
        write_resume_pdf(data, resume_pdf)
        resume_txt.write_text(_resume_text(data), encoding="utf-8")

        cover_text = build_cover_letter_text(profile, job, metrics)
        write_cover_docx(cover_text, cover_docx, profile.get("name", ""))
        write_cover_pdf(cover_text, cover_pdf)

        paths = {
            "resume_docx": str(resume_docx),
            "resume_pdf": str(resume_pdf),
            "cover_docx": str(cover_docx),
            "cover_pdf": str(cover_pdf),
        }
        pack_path.write_text(build_pack(profile, job, answers, paths), encoding="utf-8")
        prompt_path.write_text(build_llm_prompt(profile, job, _resume_text(data)), encoding="utf-8")

        current_status = (
            tracked_statuses.get(job.get("fingerprint", ""), {}).get("status")
            or job.get("status")
            or "new"
        )
        next_status = "shortlisted" if current_status in ("new", "shortlisted") else current_status
        db.set_status(
            job["id"],
            next_status,
            resume_path=str(resume_pdf),
            cover_path=str(cover_pdf),
            pack_path=str(pack_path),
        )
        tracking.record(job, next_status, has_pack=True)

        results.append(
            {
                "job_id": job["id"],
                "company": job.get("company"),
                "title": job.get("title"),
                "score": job.get("score"),
                "folder": str(folder),
                "resume_pdf": str(resume_pdf),
                "pack": str(pack_path),
            }
        )
        log(f"  [{job['score']:3}] #{job['id']} {job.get('company')} - {job.get('title')}")
        log(f"        -> {folder}")

    log(f"\nGenerated {len(results)} application pack(s) in {APPLICATIONS_DIR}")
    if results:
        log("Tracking updated. Run `python run.py sync` to publish the statuses.")
    return results
