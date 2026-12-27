
import logging
import time

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR
from app.crud.document import (
    get_document_by_id,
    update_document,
)
from app.crud.ingestion_job import (
    get_ingestion_job_by_id,
    update_ingestion_job,
)
from app.models.document_chunk import DocumentChunk
from app.services.document_chunking import (
    generate_document_chunks,
    save_document_chunks,
)
from app.services.document_extraction import extract_pdf_document
from app.services.document_image_persistence import (
    persist_document_images,
)
from app.services.document_table_persistence import (
    persist_document_tables,
)

from app.services.vector_indexing import index_document_chunks


logger = logging.getLogger(__name__)


def _get_pdf_path(file_path: str) -> Path:
    """
    Resolve the relative PDF path stored in the database.
    """
    return (BACKEND_DIR / file_path).resolve()


def _update_stage(
    db: Session,
    job_id: UUID,
    stage: str,
) -> None:
    update_ingestion_job(
        db,
        job_id,
        {
            "status": "processing",
            "stage": stage,
            "error_message": None,
        },
    )


def _get_existing_chunks(
    db: Session,
    version_id: UUID,
) -> list[DocumentChunk]:
    """
    Return chunks already persisted for this document version.
    """
    statement = (
        select(DocumentChunk)
        .where(DocumentChunk.version_id == version_id)
    )

    return list(db.scalars(statement).all())


def process_document_ingestion(
    db: Session,
    document_id: UUID,
    version_id: UUID,
    job_id: UUID,
) -> dict[str, Any]:
    """
    Run the complete synchronous ingestion pipeline.

    Logs execution time for each processing stage and
    total ingestion duration.

    The uploaded PDF is retained if ingestion fails.
    """

    current_stage = "initialization"
    stage_started = None
    stage_timings = {}

    document = get_document_by_id(db, document_id)
    job = get_ingestion_job_by_id(db, job_id)

    if document is None:
        raise ValueError("Document not found.")

    if job is None:
        raise ValueError("Ingestion job not found.")

    if job.document_id != document_id:
        raise ValueError(
            "Ingestion job does not belong to this document."
        )

    if job.version_id != version_id:
        raise ValueError(
            "Ingestion job does not belong to this version."
        )

    pdf_path = _get_pdf_path(document.file_path)

    pipeline_started = time.perf_counter()

    try:
        if not pdf_path.is_file():
            raise FileNotFoundError(
                f"Uploaded PDF was not found: {document.file_path}"
            )

        started_at = datetime.now(timezone.utc)

        update_document(
            db,
            document_id,
            {"status": "processing"},
        )

        update_ingestion_job(
            db,
            job_id,
            {
                "status": "processing",
                "stage": "starting",
                "error_message": None,
                "started_at": started_at,
                "completed_at": None,
            },
        )

        # --------------------------------------------------
        # Stage 1: PDF text extraction
        # --------------------------------------------------

        current_stage = "text_extraction"
        _update_stage(db, job_id, current_stage)

        stage_started = time.perf_counter()

        extraction_result = extract_pdf_document(pdf_path)

        total_pages = extraction_result["metadata"]["page_count"]

        update_document(
            db,
            document_id,
            {"total_pages": total_pages},
        )

        stage_timings[current_stage] = (
            time.perf_counter() - stage_started
        )

        logger.info(
            "Ingestion stage completed | document_id=%s | "
            "stage=%s | duration=%.2f seconds | pages=%s",
            document_id,
            current_stage,
            stage_timings[current_stage],
            total_pages,
        )

        # --------------------------------------------------
        # Stage 2: Text chunking and persistence
        # --------------------------------------------------

        current_stage = "text_chunking"
        _update_stage(db, job_id, current_stage)

        stage_started = time.perf_counter()

        existing_chunks = _get_existing_chunks(db, version_id)

        if existing_chunks:
            chunks_saved = len(existing_chunks)
            chunks_skipped = True
        else:
            chunks = generate_document_chunks(
                extraction_result=extraction_result,
                document_id=document_id,
                version_id=version_id,
            )

            saved_chunks = save_document_chunks(db, chunks)

            chunks_saved = len(saved_chunks)
            chunks_skipped = False

        stage_timings[current_stage] = (
            time.perf_counter() - stage_started
        )

        logger.info(
            "Ingestion stage completed | document_id=%s | "
            "stage=%s | duration=%.2f seconds | chunks=%s",
            document_id,
            current_stage,
            stage_timings[current_stage],
            chunks_saved,
        )

        # --------------------------------------------------
        # Stage 3: Table extraction and persistence
        # --------------------------------------------------

        current_stage = "table_extraction"
        _update_stage(db, job_id, current_stage)

        stage_started = time.perf_counter()

        table_result = persist_document_tables(
            db=db,
            document_id=document_id,
            version_id=version_id,
            pdf_path=pdf_path,
        )

        stage_timings[current_stage] = (
            time.perf_counter() - stage_started
        )

        logger.info(
            "Ingestion stage completed | document_id=%s | "
            "stage=%s | duration=%.2f seconds | "
            "tables=%s",
            document_id,
            current_stage,
            stage_timings[current_stage],
            table_result.get("persisted_count", 0),
        )

        # --------------------------------------------------
        # Stage 4: Image extraction and persistence
        # --------------------------------------------------

        current_stage = "image_extraction"
        _update_stage(db, job_id, current_stage)

        stage_started = time.perf_counter()

        image_result = persist_document_images(
            db=db,
            document_id=document_id,
            version_id=version_id,
            pdf_path=pdf_path,
        )

        stage_timings[current_stage] = (
            time.perf_counter() - stage_started
        )

        logger.info(
            "Ingestion stage completed | document_id=%s | "
            "stage=%s | duration=%.2f seconds | "
            "images=%s",
            document_id,
            current_stage,
            stage_timings[current_stage],
            image_result.get("persisted_count", 0),
        )

        # --------------------------------------------------
        # Stage 5: Vector indexing
        # --------------------------------------------------

        current_stage = "vector_indexing"
        _update_stage(db, job_id, current_stage)

        stage_started = time.perf_counter()

        vector_result = index_document_chunks(
            db=db,
            document_id=document_id,
            version_id=version_id,
        )

        stage_timings[current_stage] = (
            time.perf_counter() - stage_started
        )

        logger.info(
            "Ingestion stage completed | document_id=%s | "
            "stage=%s | duration=%.2f seconds | indexed_chunks=%s",
            document_id,
            current_stage,
            stage_timings[current_stage],
            vector_result["indexed_chunks"],
        )


        # --------------------------------------------------
        # Stage 6: Mark ingestion completed
        # --------------------------------------------------

        current_stage = "completion"
        stage_started = time.perf_counter()

        completed_at = datetime.now(timezone.utc)

        update_document(
            db,
            document_id,
            {"status": "completed"},
        )

        update_ingestion_job(
            db,
            job_id,
            {
                "status": "completed",
                "stage": "completed",
                "error_message": None,
                "completed_at": completed_at,
            },
        )

        stage_timings[current_stage] = (
            time.perf_counter() - stage_started
        )

        total_duration = time.perf_counter() - pipeline_started

        logger.info(
            "Document ingestion completed | document_id=%s | "
            "total_duration=%.2f seconds",
            document_id,
            total_duration,
        )

        logger.info(
            "Ingestion timing summary | document_id=%s | "
            "stage_timings=%s",
            document_id,
            stage_timings,
        )

        return {
            "success": True,
            "document_id": document_id,
            "version_id": version_id,
            "job_id": job_id,
            "status": "completed",
            "total_pages": total_pages,
            "chunks_saved": chunks_saved,
            "chunks_skipped": chunks_skipped,
            "tables": table_result,
            "images": image_result,
            "timings_seconds": {
                key: round(value, 2)
                for key, value in stage_timings.items()
            },
            "total_duration_seconds": round(total_duration, 2),
            "vectors": vector_result,
        }

    except Exception as exc:
        if stage_started is not None:
            stage_timings[current_stage] = (
                time.perf_counter() - stage_started
            )

        total_duration = time.perf_counter() - pipeline_started

        db.rollback()

        error_message = str(exc)[:4000]

        logger.exception(
            "Document ingestion failed | document_id=%s | "
            "failed_stage=%s | stage_duration=%.2f seconds | "
            "total_duration=%.2f seconds",
            document_id,
            current_stage,
            stage_timings.get(current_stage, 0),
            total_duration,
        )

        try:
            update_document(
                db,
                document_id,
                {"status": "failed"},
            )

            update_ingestion_job(
                db,
                job_id,
                {
                    "status": "failed",
                    "stage": current_stage,
                    "error_message": error_message,
                    "completed_at": datetime.now(timezone.utc),
                },
            )
        except Exception:
            db.rollback()
            logger.exception(
                "Failed to update ingestion failure status | "
                "document_id=%s",
                document_id,
            )

        return {
            "success": False,
            "document_id": document_id,
            "version_id": version_id,
            "job_id": job_id,
            "status": "failed",
            "failed_stage": current_stage,
            "error": error_message,
            "timings_seconds": {
                key: round(value, 2)
                for key, value in stage_timings.items()
            },
            "total_duration_seconds": round(total_duration, 2),
        }
