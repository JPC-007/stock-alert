from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import JobRun


def start_job(session: Session, job_name: str) -> JobRun:
    row = JobRun(job_name=job_name, start_time=datetime.utcnow(), status="running")
    session.add(row)
    session.flush()
    return row


def finish_job(
    session: Session,
    job_run: JobRun,
    status: str,
    processed_count: int,
    error_msg: str | None = None,
) -> None:
    job_run.end_time = datetime.utcnow()
    job_run.status = status
    job_run.processed_count = processed_count
    job_run.error_msg = (error_msg or "")[:2000] if error_msg else None
    session.add(job_run)
