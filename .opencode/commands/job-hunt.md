---
description: Run the daily DevOps job hunt and summarize the best matches
agent: job-hunter
---

Run the daily job hunt.

1. Run `python job-agent/run.py pipeline --days 7 --top 8`.
2. Read the top matches and the generated packs.
3. Summarize the best 5 roles in a table: score, company, title, location, why it fits, and the top 2 gaps.
4. Flag any role that is a seniority stretch or requires skills he does not have.
5. Recommend the 3 roles to apply to first, and give the exact `python job-agent/run.py apply --job ID --dry-run` command for each.

If the user passed arguments, treat them as extra filters or instructions: $ARGUMENTS
