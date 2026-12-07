import os
import sqlite3
from contextlib import closing, contextmanager
from uuid import UUID

from pydantic import BaseModel
from typing import Literal

JobStatus = Literal["queued", "running", "retrying", "succeeded", "failed", "enqueue_failed"]
STATE_PATH = os.environ.get("JOB_DATABASE", "/data/jobs.sqlite")


class Job(BaseModel):
    id: UUID
    status: JobStatus
    attempts: int
    products: int | None
    images: int | None
    error: str | None


@contextmanager
def database():
    with closing(sqlite3.connect(STATE_PATH, timeout=10)) as connection, connection:
        connection.row_factory = sqlite3.Row
        yield connection


def initialize():
    with database() as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                products INTEGER,
                images INTEGER,
                error TEXT
            );
            CREATE TABLE IF NOT EXISTS snapshot (
                singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                active_job TEXT,
                previous_job TEXT
            );
            INSERT OR IGNORE INTO snapshot (singleton) VALUES (1);
        """)


def get_job(connection, job_id: str) -> Job | None:
    row = connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return Job.model_validate(dict(row)) if row else None


def start_delivery(job_id: str, attempt: int) -> bool:
    with database() as connection:
        # A confirmed broker message can outlive an interrupted publisher transaction.
        connection.execute("INSERT OR IGNORE INTO jobs (id, status) VALUES (?, 'queued')", (job_id,))
        job = get_job(connection, job_id)
        if job.status in ("succeeded", "failed") or job.attempts > attempt:
            return False
        if job.status == "retrying" and job.attempts == attempt:
            return False
        connection.execute(
            "UPDATE jobs SET status = 'running', attempts = ? WHERE id = ?", (attempt, job_id)
        )
        return True


def finish_delivery(job_id: str, status: JobStatus, error: str | None):
    with database() as connection:
        connection.execute(
            "UPDATE jobs SET status = ?, error = ? WHERE id = ?", (status, error, job_id)
        )


def activate(job_id: str, products: int, images: int) -> set[str]:
    with database() as connection:
        connection.execute("""
            UPDATE snapshot SET active_job = ?, previous_job = active_job WHERE singleton = 1
        """, (job_id,))
        connection.execute("""
            UPDATE jobs SET status = 'succeeded', products = ?, images = ?, error = NULL WHERE id = ?
        """, (products, images, job_id))
        active, previous = connection.execute(
            "SELECT active_job, previous_job FROM snapshot WHERE singleton = 1"
        ).fetchone()
        return {generation for generation in (active, previous) if generation}


def active_job() -> str | None:
    with database() as connection:
        return connection.execute("SELECT active_job FROM snapshot WHERE singleton = 1").fetchone()[0]
