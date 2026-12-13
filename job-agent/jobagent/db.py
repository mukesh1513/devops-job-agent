"""SQLite persistence for jobs and application status."""
from __future__ import annotations

import datetime as _dt
import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .utils import DATA_DIR

DB_PATH = DATA_DIR / "jobs.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    company TEXT NOT NULL,
    title TEXT NOT NULL,
    location TEXT,
    url TEXT,
    posted_date TEXT,
    description TEXT,
    salary TEXT,
    employment_type TEXT,
    remote INTEGER DEFAULT 0,
    score INTEGER DEFAULT 0,
    score_reasons TEXT DEFAULT '[]',
    missing_skills TEXT DEFAULT '[]',
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_jobs_score ON jobs(score DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_company ON jobs(company);
CREATE INDEX IF NOT EXISTS idx_jobs_posted ON jobs(posted_date);

CREATE TABLE IF NOT EXISTS applications (
    job_id INTEGER PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'new',
    applied_at TEXT,
    resume_path TEXT,
    cover_path TEXT,
    pack_path TEXT,
    notes TEXT,
    follow_up_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
    event TEXT NOT NULL,
    detail TEXT,
    created_at TEXT NOT NULL
);
"""

STATUSES = ["new", "shortlisted", "applied", "interview", "offer", "rejected", "skipped"]


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


class DB:
    def __init__(self, path: str | Path = DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ------------------------------------------------------------------ jobs
    def upsert_job(self, job: dict[str, Any]) -> int:
        now = _now()
        existing = self.conn.execute(
            "SELECT id, description FROM jobs WHERE fingerprint = ?",
            (job["fingerprint"],),
        ).fetchone()

        if existing:
            new_desc = job.get("description") or ""
            desc = new_desc if len(new_desc) > len(existing["description"] or "") else existing["description"]
            self.conn.execute(
                """UPDATE jobs SET last_seen=?, url=COALESCE(NULLIF(?,''), url),
                   description=?, salary=COALESCE(NULLIF(?,''), salary),
                   employment_type=COALESCE(NULLIF(?,''), employment_type),
                   remote=?, is_active=1 WHERE id=?""",
                (
                    now,
                    job.get("url", ""),
                    desc,
                    job.get("salary", ""),
                    job.get("employment_type", ""),
                    int(bool(job.get("remote"))),
                    existing["id"],
                ),
            )
            self.conn.commit()
            return int(existing["id"])

        cur = self.conn.execute(
            """INSERT INTO jobs
               (fingerprint, source, company, title, location, url, posted_date,
                description, salary, employment_type, remote, first_seen, last_seen)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                job["fingerprint"],
                job.get("source", ""),
                job.get("company", ""),
                job.get("title", ""),
                job.get("location", ""),
                job.get("url", ""),
                job.get("posted_date", ""),
                job.get("description", ""),
                job.get("salary", ""),
                job.get("employment_type", ""),
                int(bool(job.get("remote"))),
                now,
                now,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def set_active(self, job_id: int, active: bool) -> None:
        self.conn.execute("UPDATE jobs SET is_active=? WHERE id=?", (int(active), job_id))
        self.conn.commit()

    def update_score(self, job_id: int, score: int, reasons: list[str], missing: list[str]) -> None:
        self.conn.execute(
            "UPDATE jobs SET score=?, score_reasons=?, missing_skills=? WHERE id=?",
            (score, json.dumps(reasons), json.dumps(missing), job_id),
        )
        self.conn.commit()

    def get_job(self, job_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            """SELECT j.*, a.status, a.applied_at, a.resume_path, a.cover_path,
                      a.pack_path, a.notes, a.follow_up_at, a.updated_at AS status_updated_at
               FROM jobs j LEFT JOIN applications a ON a.job_id = j.id
               WHERE j.id=?""",
            (job_id,),
        ).fetchone()
        return self._job_dict(row) if row else None

    def get_job_by_fingerprint(self, fingerprint: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            """SELECT j.*, a.status, a.applied_at, a.resume_path, a.cover_path,
                      a.pack_path, a.notes, a.follow_up_at, a.updated_at AS status_updated_at
               FROM jobs j LEFT JOIN applications a ON a.job_id = j.id
               WHERE j.fingerprint=?""",
            (fingerprint,),
        ).fetchone()
        return self._job_dict(row) if row else None

    def list_jobs(
        self,
        min_score: int = 0,
        status: str | None = None,
        limit: int | None = None,
        search: str | None = None,
        include_inactive: bool = False,
    ) -> list[dict[str, Any]]:
        sql = [
            """SELECT j.*, a.status, a.applied_at, a.resume_path, a.cover_path,
                      a.pack_path, a.notes, a.follow_up_at, a.updated_at AS status_updated_at
               FROM jobs j LEFT JOIN applications a ON a.job_id = j.id
               WHERE j.score >= ?"""
        ]
        params: list[Any] = [min_score]
        if not include_inactive:
            sql.append("AND j.is_active = 1")
        if status:
            if status == "new":
                sql.append("AND (a.status IS NULL OR a.status = 'new')")
            else:
                sql.append("AND a.status = ?")
                params.append(status)
        if search:
            sql.append("AND (j.title LIKE ? OR j.company LIKE ? OR j.location LIKE ?)")
            like = f"%{search}%"
            params.extend([like, like, like])
        sql.append("ORDER BY j.score DESC, j.posted_date DESC, j.id DESC")
        if limit:
            sql.append("LIMIT ?")
            params.append(limit)
        rows = self.conn.execute(" ".join(sql), params).fetchall()
        return [self._job_dict(r) for r in rows]

    def jobs_for_tailoring(self, min_score: int = 55, limit: int = 10) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """SELECT j.*, a.status FROM jobs j
               LEFT JOIN applications a ON a.job_id = j.id
               WHERE j.score >= ?
                 AND (a.status IS NULL OR a.status IN ('new','shortlisted'))
               ORDER BY j.score DESC, j.posted_date DESC
               LIMIT ?""",
            (min_score, limit),
        ).fetchall()
        return [self._job_dict(r) for r in rows]

    def _job_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        for key in ("score_reasons", "missing_skills"):
            try:
                d[key] = json.loads(d.get(key) or "[]")
            except (TypeError, ValueError):
                d[key] = []
        return d

    # ---------------------------------------------------------- applications
    def set_status(self, job_id: int, status: str, **fields: Any) -> None:
        if status not in STATUSES:
            raise ValueError(f"Unknown status {status!r}. Use one of: {', '.join(STATUSES)}")
        now = _now()
        existing = self.conn.execute(
            "SELECT job_id FROM applications WHERE job_id=?", (job_id,)
        ).fetchone()
        if existing:
            sets = ["status=?", "updated_at=?"]
            params: list[Any] = [status, now]
            for key, value in fields.items():
                if key in {"resume_path", "cover_path", "pack_path", "notes", "follow_up_at", "applied_at"}:
                    sets.append(f"{key}=?")
                    params.append(value)
            params.append(job_id)
            self.conn.execute(f"UPDATE applications SET {', '.join(sets)} WHERE job_id=?", params)
        else:
            applied_at = fields.get("applied_at") or (now if status == "applied" else None)
            self.conn.execute(
                """INSERT INTO applications
                   (job_id, status, applied_at, resume_path, cover_path, pack_path, notes, follow_up_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    job_id,
                    status,
                    applied_at,
                    fields.get("resume_path"),
                    fields.get("cover_path"),
                    fields.get("pack_path"),
                    fields.get("notes"),
                    fields.get("follow_up_at"),
                    now,
                ),
            )
        self.conn.execute(
            "INSERT INTO events (job_id, event, detail, created_at) VALUES (?,?,?,?)",
            (job_id, f"status:{status}", json.dumps(fields, default=str), now),
        )
        self.conn.commit()

    def status_counts(self) -> dict[str, int]:
        rows = self.conn.execute(
            """SELECT COALESCE(a.status, 'new') AS status, COUNT(*) AS n
               FROM jobs j LEFT JOIN applications a ON a.job_id = j.id
               WHERE j.is_active = 1
               GROUP BY COALESCE(a.status, 'new')"""
        ).fetchall()
        counts = {s: 0 for s in STATUSES}
        for row in rows:
            counts[row["status"]] = row["n"]
        return counts

    def source_counts(self) -> list[tuple[str, int]]:
        rows = self.conn.execute(
            "SELECT source, COUNT(*) AS n FROM jobs WHERE is_active = 1 GROUP BY source ORDER BY n DESC"
        ).fetchall()
        return [(r["source"], r["n"]) for r in rows]

    def stats(self) -> dict[str, Any]:
        total = self.conn.execute("SELECT COUNT(*) AS n FROM jobs WHERE is_active = 1").fetchone()["n"]
        high = self.conn.execute(
            "SELECT COUNT(*) AS n FROM jobs WHERE is_active = 1 AND score >= 70"
        ).fetchone()["n"]
        avg = self.conn.execute(
            "SELECT COALESCE(AVG(score),0) AS s FROM jobs WHERE is_active = 1"
        ).fetchone()["s"]
        applied = self.conn.execute(
            "SELECT COUNT(*) AS n FROM applications WHERE status IN ('applied','interview','offer')"
        ).fetchone()["n"]
        interviews = self.conn.execute(
            "SELECT COUNT(*) AS n FROM applications WHERE status IN ('interview','offer')"
        ).fetchone()["n"]
        return {
            "total_jobs": total,
            "high_matches": high,
            "avg_score": round(float(avg), 1),
            "applied": applied,
            "interviews": interviews,
            "status_counts": self.status_counts(),
        }

    def followups(self, within_days: int = 7) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """SELECT j.id, j.company, j.title, a.status, a.applied_at, a.follow_up_at
               FROM applications a JOIN jobs j ON j.id = a.job_id
               WHERE a.status IN ('applied','interview')
                 AND (a.follow_up_at IS NULL OR date(a.follow_up_at) <= date('now', ?))
               ORDER BY a.applied_at ASC""",
            (f"+{within_days} days",),
        ).fetchall()
        return [dict(r) for r in rows]

    def prune_old(self, days: int = 45) -> int:
        cur = self.conn.execute(
            "DELETE FROM jobs WHERE last_seen < date('now', ?) AND id NOT IN (SELECT job_id FROM applications)",
            (f"-{days} days",),
        )
        self.conn.commit()
        return cur.rowcount
