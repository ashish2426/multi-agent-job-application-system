"""SQLite persistence layer for candidates, job postings, and application tracking."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import get_args

from src.models.schemas import (
    ApplicationRecord,
    ApplicationStatus,
    CandidateProfile,
    GeneratedDocuments,
    JobPostingRecord,
    MatchResult,
    ResearchReport,
    ValidationResult,
)

VALID_APPLICATION_STATUSES = set(get_args(ApplicationStatus))


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobApplicationRepository:
    """Thread-safe SQLite repository for candidates, jobs, and application tracking."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def initialize_schema(self) -> None:
        """Create database tables if they do not exist."""
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS candidates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT,
                    phone TEXT,
                    location TEXT,
                    headline TEXT NOT NULL DEFAULT '',
                    years_experience REAL NOT NULL DEFAULT 0.0,
                    skills_json TEXT NOT NULL DEFAULT '[]',
                    resume_text TEXT NOT NULL,
                    resume_filename TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_name TEXT NOT NULL,
                    job_title TEXT NOT NULL,
                    job_url TEXT,
                    location TEXT,
                    job_description TEXT NOT NULL DEFAULT '',
                    research_report_json TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL UNIQUE,
                    candidate_id INTEGER NOT NULL,
                    job_id INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Drafted',
                    compatibility_score REAL NOT NULL DEFAULT 0.0,
                    validation_passed INTEGER NOT NULL DEFAULT 0,
                    match_result_json TEXT NOT NULL,
                    generated_documents_json TEXT NOT NULL,
                    validation_result_json TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE,
                    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE
                );
                """
            )

    # --- Candidate Operations ---

    def save_candidate(self, candidate: CandidateProfile) -> CandidateProfile:
        """Insert a candidate profile and return it with assigned database ID."""
        created_at = candidate.created_at.isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO candidates (
                    full_name, email, phone, location, headline,
                    years_experience, skills_json, resume_text, resume_filename, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    candidate.full_name,
                    candidate.email,
                    candidate.phone,
                    candidate.location,
                    candidate.headline,
                    candidate.years_experience,
                    json.dumps(candidate.skills),
                    candidate.resume_text,
                    candidate.resume_filename,
                    created_at,
                ),
            )
            candidate_id = cur.lastrowid
        return candidate.model_copy(update={"id": candidate_id})

    def get_candidate(self, candidate_id: int) -> CandidateProfile | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM candidates WHERE id = ?", (candidate_id,)
            ).fetchone()
        return self._row_to_candidate(row) if row else None

    def list_candidates(self) -> list[CandidateProfile]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM candidates ORDER BY id DESC"
            ).fetchall()
        return [self._row_to_candidate(row) for row in rows]

    @staticmethod
    def _row_to_candidate(row: sqlite3.Row) -> CandidateProfile:
        return CandidateProfile(
            id=row["id"],
            full_name=row["full_name"],
            email=row["email"],
            phone=row["phone"],
            location=row["location"],
            headline=row["headline"],
            years_experience=row["years_experience"],
            skills=json.loads(row["skills_json"]),
            resume_text=row["resume_text"],
            resume_filename=row["resume_filename"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    # --- Job Posting Operations ---

    def save_job_posting(self, job: JobPostingRecord) -> JobPostingRecord:
        """Insert a job posting and optional research report."""
        created_at = job.created_at.isoformat()
        report_json = job.research_report.model_dump_json() if job.research_report else None
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO jobs (
                    company_name, job_title, job_url, location,
                    job_description, research_report_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job.company_name,
                    job.job_title,
                    job.job_url,
                    job.location,
                    job.job_description,
                    report_json,
                    created_at,
                ),
            )
            job_id = cur.lastrowid
        return job.model_copy(update={"id": job_id})

    def get_job_posting(self, job_id: int) -> JobPostingRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return self._row_to_job(row) if row else None

    def list_job_postings(self) -> list[JobPostingRecord]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC").fetchall()
        return [self._row_to_job(row) for row in rows]

    @staticmethod
    def _row_to_job(row: sqlite3.Row) -> JobPostingRecord:
        report = (
            ResearchReport.model_validate_json(row["research_report_json"])
            if row["research_report_json"]
            else None
        )
        return JobPostingRecord(
            id=row["id"],
            company_name=row["company_name"],
            job_title=row["job_title"],
            job_url=row["job_url"],
            location=row["location"],
            job_description=row["job_description"],
            research_report=report,
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    # --- Application Tracking Operations ---

    def save_application(self, application: ApplicationRecord) -> ApplicationRecord:
        """Persist a complete multi-agent job application record."""
        now_iso = _utc_iso()
        created_iso = application.created_at.isoformat() if application.created_at else now_iso
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO applications (
                    run_id, candidate_id, job_id, status, compatibility_score,
                    validation_passed, match_result_json, generated_documents_json,
                    validation_result_json, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    application.run_id,
                    application.candidate_id,
                    application.job_id,
                    application.status,
                    application.compatibility_score,
                    1 if application.validation_passed else 0,
                    application.match_result.model_dump_json(),
                    application.generated_documents.model_dump_json(),
                    application.validation_result.model_dump_json(),
                    application.notes,
                    created_iso,
                    now_iso,
                ),
            )
            app_id = cur.lastrowid
        saved = self.get_application(app_id)
        assert saved is not None
        return saved

    def get_application(self, application_id: int) -> ApplicationRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT a.*, c.full_name AS candidate_name,
                       j.company_name AS company_name, j.job_title AS job_title
                FROM applications a
                JOIN candidates c ON a.candidate_id = c.id
                JOIN jobs j ON a.job_id = j.id
                WHERE a.id = ?
                """,
                (application_id,),
            ).fetchone()
        return self._row_to_application(row) if row else None

    def list_applications(self, status: ApplicationStatus | None = None) -> list[ApplicationRecord]:
        query = """
            SELECT a.*, c.full_name AS candidate_name,
                   j.company_name AS company_name, j.job_title AS job_title
            FROM applications a
            JOIN candidates c ON a.candidate_id = c.id
            JOIN jobs j ON a.job_id = j.id
        """
        params: tuple = ()
        if status is not None:
            query += " WHERE a.status = ?"
            params = (status,)
        query += " ORDER BY a.updated_at DESC, a.id DESC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_application(row) for row in rows]

    def update_application_status(
        self,
        application_id: int,
        status: ApplicationStatus,
        notes: str | None = None,
    ) -> ApplicationRecord | None:
        if status not in VALID_APPLICATION_STATUSES:
            raise ValueError(f"Unsupported status '{status}'.")
        updated_at = _utc_iso()
        with self._connect() as conn:
            if notes is None:
                cur = conn.execute(
                    "UPDATE applications SET status = ?, updated_at = ? WHERE id = ?",
                    (status, updated_at, application_id),
                )
            else:
                cur = conn.execute(
                    "UPDATE applications SET status = ?, notes = ?, updated_at = ? WHERE id = ?",
                    (status, notes, updated_at, application_id),
                )
            if cur.rowcount == 0:
                return None
        return self.get_application(application_id)

    def delete_application(self, application_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM applications WHERE id = ?", (application_id,))
            return cur.rowcount > 0

    def get_status_counts(self) -> dict[str, int]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS count FROM applications GROUP BY status"
            ).fetchall()
        return {row["status"]: int(row["count"]) for row in rows}

    @staticmethod
    def _row_to_application(row: sqlite3.Row) -> ApplicationRecord:
        return ApplicationRecord(
            id=row["id"],
            run_id=row["run_id"],
            candidate_id=row["candidate_id"],
            job_id=row["job_id"],
            candidate_name=row["candidate_name"],
            company_name=row["company_name"],
            job_title=row["job_title"],
            status=row["status"],
            compatibility_score=row["compatibility_score"],
            validation_passed=bool(row["validation_passed"]),
            match_result=MatchResult.model_validate_json(row["match_result_json"]),
            generated_documents=GeneratedDocuments.model_validate_json(
                row["generated_documents_json"]
            ),
            validation_result=ValidationResult.model_validate_json(
                row["validation_result_json"]
            ),
            notes=row["notes"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
