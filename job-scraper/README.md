# Company Job Opening Collector

A Python script that fetches the latest job openings from top **product** and
**service** based companies' own career pages, keeps only the postings from the
**last 3 days** (configurable), and saves them into a table with:

| Company | Category | Job Title | Location | Posted Date | Experience | Job URL | Source |

Output is written as **CSV** and **Excel (.xlsx)** into the `output/` folder.

---

## Step-by-step setup (Windows)

### 1. Install Python
If you don't have Python yet, download it from https://www.python.org/downloads/
(Windows installer) and tick **"Add Python to PATH"** during installation.
This project was tested on Python 3.12.

### 2. Open a terminal in the project folder
```powershell
cd "C:\Users\Mukesh15\OneDrive\Documents\Default Project\job-scraper"
```

### 3. Install the required libraries (one time)
```powershell
pip install -r requirements.txt
```
This installs `requests`, `openpyxl` (Excel export) and `beautifulsoup4` (HTML parsing).

### 4. Run the script
```powershell
python scrape_jobs.py
```
That's it. It will:
- Fetch job postings from all 20 companies
- Keep only jobs posted in the **last 3 days**
- Save `output\jobs_YYYY-MM-DD.csv` and `output\jobs_YYYY-MM-DD.xlsx`

### Optional settings
| Command | What it does |
| --- | --- |
| `python scrape_jobs.py --days 7` | Keep jobs from the last 7 days |
| `python scrape_jobs.py --days 0` | Keep **everything** collected (no date filter) |
| `python scrape_jobs.py --company Google,NVIDIA` | Only process these companies (comma-separated) |

---

## Which companies work out of the box

Verified working (data from the companies' own ATS/API):

| Company | How it is fetched |
| --- | --- |
| Google | server-rendered career page (HTML) |
| Amazon | amazon.jobs search JSON API |
| Adobe | Workday CXS API |
| Salesforce | Workday CXS API |
| NVIDIA | Workday CXS API |
| Netflix | Eightfold careers platform (embedded JSON) |
| Airbnb | Greenhouse Job Board API |
| Apple | jobs.apple.com (HTML) |
| Uber | uber.com careers page (HTML, no posted date) |
| Accenture | Workday CXS API |
| Deloitte | JSON-LD on deloitte.com |

**Why some companies show `WARN` (0 jobs):**
- **Meta, IBM, TCS, Infosys, Wipro, HCL, Capgemini, Tech Mahindra** – their
  career sites sit behind bot protection (Akamai / 403 / reCAPTCHA) or render
  jobs only with JavaScript, so a simple script cannot read them.
- The script never crashes on these; it just reports `WARN` and continues.

> Note: when a source has no posted date (e.g. Google, Uber), those jobs are
> excluded from the `--days` filter. Use `--days 0` to include them.

---

## Project structure

```
job-scraper/
├── scrape_jobs.py        # main script (run this)
├── companies.json        # company list + connection details (edit to add/remove)
├── scrapers/
│   ├── base.py           # HTTP helpers, date parsing, experience extraction
│   ├── workday.py        # Workday ATS strategy
│   ├── greenhouse.py     # Greenhouse ATS strategy
│   ├── amazon.py         # amazon.jobs strategy
│   ├── eightfold.py      # Eightfold platform strategy (Netflix)
│   └── html.py           # generic HTML / JSON-LD strategy
├── requirements.txt
├── output/               # CSV + Excel files are written here
└── README.md
```

---

## How to add or change companies

Edit `companies.json`. Example – add a company on Greenhouse:

```json
{ "name": "Stripe", "category": "Product", "strategy": "greenhouse",
  "boardToken": "stripe" }
```

The board token is the name in the company's careers URL, e.g.
`boards.greenhouse.io/stripe`.

Add a Workday company (the 3 values come from the company's `myworkdayjobs.com`
careers URL — open it and copy host / tenant / site):

```json
{ "name": "NVIDIA", "category": "Product", "strategy": "workday",
  "host": "nvidia.wd5.myworkdayjobs.com", "tenant": "nvidia",
  "site": "NVIDIAExternalCareerSite" }
```

For HTML scraping, point `jobsUrl` at the job listing page; the script first
tries JSON-LD (`JobPosting` schema), then common job-card markup.

---

## How the columns are filled

- **Posted Date** – from the ATS field (`postedOn`, `first_published`,
  `datePosted`, embedded timestamps, or "Posted Today / 2 days ago" text).
- **Experience** – detected from the job title (Senior / Staff / Lead / Manager /
  Junior / Intern …) or years patterns like "5-8 years" in descriptions.
- **Job URL** – direct link to the posting on the company's careers site.

## Tips

- Re-run the script every day to keep a rolling 3-day snapshot.
- The Excel file has a filter row, so you can sort/filter by company, date or
  experience directly in Excel.
- Be respectful: the script makes a few dozen requests per run and pauses
  naturally per company; do not schedule it more than a few times per day.
