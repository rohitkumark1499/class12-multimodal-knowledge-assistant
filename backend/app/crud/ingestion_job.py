
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ingestion_job import IngestionJob


def create_ingestion_job(db: Session, job_data: dict):
    try:
        job = IngestionJob(**job_data)
        db.add(job)
        db.commit()
        db.refresh(job)
        return job
    except Exception:
        db.rollback()
        raise


def get_ingestion_job_by_id(db: Session, job_id):
    return db.get(IngestionJob, job_id)


def get_jobs_by_document(db: Session, document_id):
    statement = (
        select(IngestionJob)
        .where(IngestionJob.document_id == document_id)
        .order_by(IngestionJob.created_at.desc())
    )
    return list(db.scalars(statement).all())


def get_jobs_by_status(db: Session, status: str):
    statement = (
        select(IngestionJob)
        .where(IngestionJob.status == status)
        .order_by(IngestionJob.created_at.desc())
    )
    return list(db.scalars(statement).all())


def update_ingestion_job(db: Session, job_id, update_data: dict):
    job = get_ingestion_job_by_id(db, job_id)

    if job is None:
        return None

    allowed_fields = [
        "version_id", "status", "stage", "error_message",
        "retry_count", "started_at", "completed_at"
    ]

    try:
        for key, value in update_data.items():
            if key in allowed_fields:
                setattr(job, key, value)

        db.commit()
        db.refresh(job)
        return job
    except Exception:
        db.rollback()
        raise


def delete_ingestion_job(db: Session, job_id):
    job = get_ingestion_job_by_id(db, job_id)

    if job is None:
        return None

    try:
        db.delete(job)
        db.commit()
        return job
    except Exception:
        db.rollback()
        raise
