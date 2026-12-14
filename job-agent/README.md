# DevOps Job Agent

A local, free job-hunting pipeline built around Mukeshkannan's profile. It:

1. **Searches** real job boards and company ATS pages.
2. **Scores** every job against the resume (title, skills, seniority, location, recency).
3. **Tailors** a one-page ATS resume + cover letter for each shortlisted role.
4. **Assists** applications: opens the real form, prefills known fields, uploads the resume, stops before Submit.
5. **Tracks** applications, follow-ups, and interview prep.
6. **Publishes** a static dashboard you can host for ₹0.

No paid server, database, or LLM API is required. The default tailoring is deterministic and uses only verified profile content.

---

## Quick start

```powershell
cd "C:\Users\Mukesh15\OneDrive\Documents\Default Project\job-agent"
python -m pip install -r requirements.txt
python run.py doctor
python run.py pipeline --days 7 --top 8
```

Then:

```powershell
python run.py list --min-score 60
python run.py apply --job 22 --dry-run
python run.py dashboard
```

Open `dashboard/index.html`, or serve it locally:

```powershell
python run.py serve
```

---

## Commands

| Command | What it does |
| --- | --- |
| `python run.py pipeline --days 7 --top 8` | Search, score, tailor top 8, rebuild dashboard |
| `python run.py search --days 7` | Collect jobs only |
| `python run.py match` | Re-score all jobs |
| `python run.py list --min-score 60` | Ranked list |
| `python run.py tailor --job 22` | Resume + cover letter + pack for one job |
| `python run.py tailor --top 10 --min-score 60` | Batch tailor |
| `python run.py apply --job 22 --dry-run` | Print the application checklist |
| `python run.py apply --job 22` | Open browser, prefill, review, submit manually |
| `python run.py interview --job 22` | Interview questions + STAR stories + study plan |
| `python run.py mark 22 applied` | Track an application and set a 7-day follow-up |
| `python run.py mark --fingerprint FP applied` | Track a baseline job that is not in the local DB |
| `python run.py sync` | Pull hosted tracking, refresh the baseline, rebuild the dashboard |
| `python run.py stats` | Funnel and source stats |
| `python run.py followups` | Applications due for follow-up |
| `python run.py links` | LinkedIn/Naukri/Foundit/Instahyre search links |
| `python run.py dashboard` | Rebuild the static dashboard |
| `python run.py serve --port 8787` | Serve the dashboard locally |
| `python run.py doctor` | Check dependencies and config |
| `python run.py prune --days 45` | Remove old untracked jobs |

Use `--profile`, `--config`, and `--db` before the subcommand to override paths.

---

## Free hosting (no monthly bill)

The dashboard is a static site: `index.html` plus `jobs.json` and `robots.txt` (noindex). Pick one:

### Publish this folder first

This project folder is its own Git repository. The parent `Documents` folder is a different repository - do not commit from there. From this folder:

```powershell
git remote add origin https://github.com/<your-username>/devops-job-agent.git
git branch -M main
git push -u origin main
```

Create the empty repository on GitHub first. `profile/profile.json`, `profile/answers.json`, `data/*.db`, and `output/` are gitignored and must stay private. The public baseline `data/jobs_seed.json` and `data/tracking.json` are committed on purpose.

### Option A - GitHub Pages (free, automated daily)

1. Create the GitHub repository and push as shown above.
2. In **Settings -> Pages**, set **Source** to **GitHub Actions**.
3. The workflow `.github/workflows/job-agent.yml` runs daily at 08:00 IST, and on every push to `main`, deploying `job-agent/dashboard`.
4. Your dashboard: `https://<username>.github.io/<repo>/`.

Without the optional secrets, the daily workflow uses `profile/public.json` plus the committed `data/jobs_seed.json` baseline, so the page still shows real jobs when GitHub's runners are blocked by a board. With `PROFILE_JSON`, it uses the full private profile for matching and tailoring.

#### One-click tracking from the hosted dashboard

Each job card has **Update on GitHub**. It opens a pre-filled issue; submit it and `.github/workflows/track-status.yml`:

1. validates that the issue came from the repository owner;
2. updates `job-agent/data/tracking.json`;
3. commits it and redeploys the dashboard;
4. comments on and closes the issue.

No backend, database, or paid service is needed. Local alternative:

```powershell
python run.py mark --fingerprint <fingerprint> applied
python run.py sync
git add data/tracking.json data/jobs_seed.json
git commit -m "Update application tracking"
git push
```

The hosted Action rebuilds the dashboard on the next run. You can also commit `dashboard/` if you want the generated HTML in the repository.

#### Private resumes and cover letters in the Action

The Action can generate real packs from your full profile and upload them as an **encrypted artifact**. They are never committed to the public site.

Add these repository secrets under **Settings -> Secrets and variables -> Actions**:

| Secret | Value |
| --- | --- |
| `PROFILE_JSON` | Entire contents of `job-agent/profile/profile.json` |
| `ANSWERS_JSON` | Entire contents of `job-agent/profile/answers.json` (optional) |
| `METRICS_JSON` | Entire contents of `job-agent/profile/metrics.json` (optional) |
| `PACK_PASSWORD` | A strong password you choose for the encrypted artifact |

With `PROFILE_JSON` and `PACK_PASSWORD` set, the daily run tailors the top 8 jobs and uploads `application-packs-<run>.7z` to the run's **Artifacts** section. The archive uses AES-256 with encrypted filenames; download it, open it with `PACK_PASSWORD`, and keep it private.

If those secrets are absent, the Action still refreshes the dashboard and skips documents. Local generation remains available with `python run.py tailor --job ID`.

`profile/profile.json`, `profile/answers.json`, `data/*.db`, and `output/` stay gitignored.

### Option B - Cloudflare Pages (free, private repo)

Connect the repo, set the build command to:

```text
python job-agent/run.py --profile job-agent/profile/public.json pipeline --days 7 --top 0 --no-tailor --seed
```

Set the output directory to `job-agent/dashboard`. Cloudflare's free tier supports private repos.

### Option C - Netlify Drop (free, zero setup)

1. Run `python run.py dashboard`.
2. Drag the `dashboard` folder onto <https://app.netlify.com/drop>.
3. Re-drop after each refresh. No account required for a temporary deploy; sign in to keep it.

### Option D - local only

Open `dashboard/index.html` directly or run `python run.py serve`.

**Do not host** `profile/profile.json`, `profile/answers.json`, `output/applications/`, or any resume. Those contain personal data.

---

## Free API keys (optional, better India coverage)

The built-in sources work without keys. For more India-specific jobs, add free keys:

### Adzuna (aggregates Indian job boards)

1. Sign up at <https://developer.adzuna.com/>.
2. Create an app; copy the App ID and App Key.
3. Set them:

```powershell
$env:ADZUNA_APP_ID="your-id"
$env:ADZUNA_APP_KEY="your-key"
```

### Jooble

1. Request a free key at <https://jooble.org/api/about>.
2. Set:

```powershell
$env:JOOBLE_API_KEY="your-key"
```

You can also create `job-agent/.env`:

```text
ADZUNA_APP_ID=...
ADZUNA_APP_KEY=...
JOOBLE_API_KEY=...
```

`run.py` loads `.env` automatically.

### Why LinkedIn/Naukri are not scraped

LinkedIn returns HTTP 429 to automated requests; Naukri returns a reCAPTCHA challenge. Both prohibit scraping in their terms. The agent gives you **real search links** and an **assisted apply** flow instead. That keeps the account safe.

---

## How matching works

Score = title (35) + skills (30) + seniority (15) + location (12) + recency (8), minus penalties.

- **Title:** DevOps, SRE, Platform, Cloud, Infrastructure, Kubernetes, Release.
- **Skills:** weighted Azure, Kubernetes/AKS, Docker, Terraform, Azure Pipelines, CI/CD, Python, Linux, Ansible, monitoring.
- **Seniority:** 3-4 years scores best; 5-6 is a stretch; 8+ and staff/principal/manager are penalized.
- **Location:** Bengaluru/Hyderabad/Chennai/Pune, India, remote India/APAC/worldwide.
- **Recency:** newer postings score higher.
- **Gaps:** market skills mentioned in the JD but absent from the profile (Helm, ArgoCD, Prometheus, Jenkins, etc.).

The score is a prioritization tool, not a prediction. A 95 means "read this first", not "you will get an interview".

---

## How tailoring works

- Picks the summary variant (DevOps / SRE / Platform / Cloud) that matches the title.
- Reorders experience bullets by keyword overlap and guarantees coverage of CI/CD, Kubernetes, IaC, observability, and AIOps.
- Merges skills into a compact one-page layout.
- Generates DOCX + PDF + plain text.
- Generates a cover letter, application pack, and interview prep.
- Adds metrics **only** from `profile/metrics.json`.

### Add real metrics

Open `profile/metrics.json` and fill only what you can defend:

```json
{
  "deploy_time_reduction": "40%",
  "manual_effort_reduction": "60%",
  "mttr_reduction": "30%"
}
```

If a value is blank, the bullet keeps qualitative wording. Never invent a number - interviewers ask for the baseline and method.

---

## Assisted apply vs auto-apply

`python run.py apply --job ID`:

1. Opens the real posting in Chromium.
2. Prefills name, email, phone, LinkedIn, company, title, notice period, salary, and uploads the resume.
3. **Stops.** You review and click Submit.

This is deliberate. Mass auto-submission:

- violates the terms of LinkedIn, Naukri, Indeed, and most ATS portals;
- triggers CAPTCHAs and account restrictions;
- sends untailored applications that hurt your response rate;
- can submit wrong answers to salary/notice questions.

The agent is designed to remove typing, not judgement.

---

## OpenCode agent and commands

This project includes:

- `.opencode/agents/job-hunter.md` - a primary agent with the full workflow and guardrails.
- `.opencode/commands/job-hunt.md` - `/job-hunt`
- `.opencode/commands/job-tailor.md` - `/job-tailor <id>`
- `.opencode/commands/job-apply.md` - `/job-apply <id>`
- `.opencode/commands/job-interview.md` - `/job-interview <id>`
- `.opencode/commands/job-dashboard.md` - `/job-dashboard`

Select **job-hunter** in OpenCode, then run `/job-hunt`.

---

## Project structure

```text
job-agent/
  run.py                     CLI
  config.json                sources, titles, locations, search links
  profile/
    profile.json             full private profile (gitignored)
    public.json              sanitized profile for public hosting
    metrics.json             real metrics you fill in
    answers.json             application form answers (gitignored)
  jobagent/
    db.py                    SQLite jobs + applications
    dashboard.py             static dashboard builder
    snapshot.py              public baseline + CI import
    tracking.py              public-safe status persistence
    github_issue.py          validates one-click tracking issues
    sources/                 Greenhouse, Ashby, Lever, Remotive, Jobicy,
                             Himalayas, Amazon, Workday, Cutshort, Adzuna, Jooble
    agents/
      search.py              collect + filter + dedupe
      match.py               scoring
      tailor.py              resume/cover/pack generation
      apply.py               assisted apply
      interview.py           interview prep
      tracker.py             status + follow-ups
    templates/dashboard.html
    templates/_dashboard_styles.css
    templates/_dashboard_app.js
  dashboard/                 generated static site (host this)
  output/applications/       generated resumes and packs (private)
  data/jobs_seed.json        public baseline snapshot
  data/tracking.json         public-safe application statuses
  data/jobs.db               SQLite database
```

---

## 30-day plan

**Week 1 - foundation**

- Fill real metrics in `profile/metrics.json`.
- Create a GitHub account and pin 3 repos: Terraform AKS, Azure Pipelines YAML, Ansible + Kubernetes manifests.
- Update LinkedIn headline: `Azure DevOps Engineer | AKS | Terraform | CI/CD | Kubernetes`.
- Run the pipeline daily.

**Week 2 - volume with quality**

- Apply to 5-8 well-matched roles per day, not 50.
- Use the tailored pack for every application.
- Track every application; follow up after 7 days.
- Prioritise Cutshort, LinkedIn, Naukri, and company career pages.

**Week 3 - close the gaps**

- Learn Helm and ArgoCD basics; add a small GitOps project.
- Add GitHub Actions and Prometheus/Grafana to the portfolio.
- Practise AKS troubleshooting and Terraform state questions.

**Week 4 - interviews**

- Run `/job-interview` for every shortlisted role.
- Do 2 mock interviews.
- Prepare 5 STAR stories with real numbers.
- Negotiate with the 7.5-8 LPA target; do not undersell.

---

## Honest limits

- **No tool can guarantee a job.** This improves volume, relevance, and preparation; it does not replace referrals, interview performance, or market conditions.
- Sources break when companies change their career sites. The agent logs failures and continues.
- LinkedIn/Naukri/Indeed are intentionally not scraped.
- Salary figures are targets, not guarantees.
- Generated resumes must be reviewed for truth before sending.

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `No jobs collected` | Run `python run.py doctor`; check source logs; add Adzuna/Jooble keys; try `--days 0` |
| `HTTP 429` | Rate limiting. Wait an hour and rerun. Do not loop. |
| PDF looks cramped | Shorten the summary or remove a skill category; keep one page |
| Playwright missing | `pip install -r requirements-apply.txt` then `python -m playwright install chromium` |
| Dashboard empty | Run `search`, `match`, then `dashboard` |
| Only a few jobs on the hosted site | Run `python run.py sync` locally and push `data/jobs_seed.json`; the baseline survives fresh CI databases |
| Action does not upload documents | Add `PROFILE_JSON` and `PACK_PASSWORD` repository secrets; check the run Summary for "Tailored packs" |
| Tracking button does nothing | Submit the pre-filled issue; only the repo owner's issues are processed. Check the `Update application tracking` workflow |
| Tracking workflow cannot push | **Settings -> Actions -> General -> Workflow permissions**: allow read and write. Branch protection must also permit the bot to push `main` |
| `mark` says job not found | Use the numeric ID from `python run.py list`, or `--fingerprint` for a baseline job |
| PowerShell blocks activation | Use `python -m pip` directly; no venv activation needed |
| OneDrive path issues | The scripts use absolute paths from `run.py`; run from any directory |

---

## Data and privacy

- `data/jobs.db`, `output/`, `profile/profile.json`, and `profile/answers.json` are gitignored.
- `data/jobs_seed.json` and `data/tracking.json` are committed. They contain only public job fields, statuses, and scores - no email, phone, resume path, or notes.
- The public dashboard excludes email, phone, LinkedIn, resumes, and notes.
- Hosted resumes are uploaded only as an AES-256 encrypted artifact, never as site files.
- `.env` is gitignored.
- Nothing is sent to a third-party LLM by default.
