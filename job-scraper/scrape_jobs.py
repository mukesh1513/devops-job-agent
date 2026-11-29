#!/usr/bin/env python3
"""Collect recent job openings (default: last 3 days) from top product and
service companies and export them to CSV + Excel.

Usage:
    python scrape_jobs.py                 # last 3 days
    python scrape_jobs.py --days 7        # last 7 days
    python scrape_jobs.py --days 0        # include everything (no date filter)
    python scrape_jobs.py --company Google,NVIDIA   # only these companies
"""
import argparse
import csv
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scrapers import STRATEGIES  # noqa: E402
from scrapers.base import extract_experience  # noqa: E402

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "companies.json")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")


def load_config(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def collect(config, only=None):
    all_records = []
    summary = []
    for company in config["companies"]:
        name = company["name"]
        if only and name.lower() not in [x.lower() for x in only]:
            continue
        strategy = company.get("strategy", "html")
        scraper = STRATEGIES.get(strategy)
        print(f"Fetching {name} ({strategy}) ...")
        try:
            records = scraper(name, company)
        except Exception as e:
            print(f"  [{name}] unexpected error: {e}")
            records = []
        for rec in records:
            rec["Experience"] = rec["Experience"] or extract_experience(
                rec["Job Title"], "")
        all_records.extend(records)
        summary.append((name, len(records)))
        print(f"  -> {len(records)} jobs collected")
    return all_records, summary


def filter_recent(records, days):
    cutoff = datetime.date.today() - datetime.timedelta(days=days)
    kept, skipped_unknown = [], 0
    for rec in records:
        if rec["Posted Date"] == "Unknown":
            skipped_unknown += 1
            continue
        posted = datetime.date.fromisoformat(rec["Posted Date"])
        if posted >= cutoff:
            kept.append(rec)
    return kept, skipped_unknown


def export_csv(records, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)


def export_excel(records, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Recent Jobs"

    headers = list(records[0].keys())
    header_fill = PatternFill("solid", fgColor="1F4E78")
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for row_idx, rec in enumerate(records, 2):
        for col, h in enumerate(headers, 1):
            ws.cell(row=row_idx, column=col, value=rec[h])

    for col in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col)].width = max(
            len(str(headers[col - 1])) + 4, 26)

    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(records) + 1}"
    wb.save(path)


def main():
    parser = argparse.ArgumentParser(description="Company job opening collector")
    parser.add_argument("--days", type=int, default=3,
                        help="Only keep jobs posted in the last N days (default 3; 0 = all)")
    parser.add_argument("--company", type=str, default=None,
                        help="Comma-separated company names to process")
    args = parser.parse_args()

    config = load_config(CONFIG_FILE)
    only = [c.strip() for c in args.company.split(",")] if args.company else None

    records, summary = collect(config, only)
    print("\n=== Collection summary ===")
    for name, count in summary:
        status = "OK " if count else "WARN"
        print(f"  [{status}] {name}: {count} jobs")

    if not records:
        print("\nNo jobs collected. Check the report above (WARN = blocked or "
              "no jobs parsed from that page).")
        return

    if args.days > 0:
        records, skipped = filter_recent(records, args.days)
        print(f"\nFiltered to last {args.days} days: {len(records)} jobs "
              f"({skipped} jobs with unknown dates excluded)")

    records.sort(key=lambda r: (r["Company"], r["Posted Date"]))
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    csv_path = os.path.join(OUTPUT_DIR, f"jobs_{datetime.date.today().isoformat()}.csv")
    xlsx_path = os.path.join(OUTPUT_DIR, f"jobs_{datetime.date.today().isoformat()}.xlsx")
    export_csv(records, csv_path)
    export_excel(records, xlsx_path)

    print(f"\nDone! Saved {len(records)} jobs to:")
    print(f"  CSV : {csv_path}")
    print(f"  XLSX: {xlsx_path}")


if __name__ == "__main__":
    main()
