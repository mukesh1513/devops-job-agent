---
description: Tailor a resume and cover letter for one job
agent: job-hunter
---

Tailor the application pack for job $1.

1. Run `python job-agent/run.py tailor --job $1`.
2. Read `Application_Pack.md`, `Resume.txt`, and the job description.
3. Check that every resume line is supported by `job-agent/profile/profile.json`. Remove or soften anything that is not.
4. Improve the summary and bullets for this specific JD, but do not invent metrics. If a number is missing, ask for the real one.
5. Confirm the resume is one page and ATS-safe.
6. Tell me the output folder and the three strongest talking points for this role.

If no job ID was given, run `python job-agent/run.py list --min-score 60` first and ask which one to tailor.
