---
description: Assisted application - prefill the form, review, and submit manually
agent: job-hunter
---

Assisted apply for job $1.

1. Run `python job-agent/run.py apply --job $1 --dry-run` and show me the checklist.
2. Read the pack at `job-agent/output/applications/` for this job.
3. Load the `browser` skill. Open the real posting URL in the browser.
4. Fill the fields you can identify from `job-agent/profile/answers.json` and upload the tailored resume. If the site requires a login, ask me to log in; do not guess credentials.
5. Stop before clicking Submit. Show me a screenshot and a short summary of what was filled and what still needs my input.
6. Only submit if I explicitly say "submit". Then mark it and publish the status: `python job-agent/run.py mark $1 applied` and `python job-agent/run.py sync`.

If no job ID was given, ask which job to apply to.
