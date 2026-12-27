
import hashlib
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.ingestion_job import IngestionJob
from app.models.subject import Subject


MAX_FILE_SIZE = 25 * 1024 * 1024

STORAGE_DIR = BACKEND_DIR / "storage" / "documents"


def upload_document(
    db: Session,
    file: UploadFile,
    title: str,
    subject_id: uuid.UUID,
    uploaded_by: uuid.UUID,
    description: str | None = None,
):
    """
    Validate and upload a PDF document.

    Creates Document, DocumentVersion and IngestionJob
    records within a single database transaction.
    """

    saved_file_path = None

    try:
        # 1. Validate filename and extension.
        original_filename = (file.filename or "").replace("\\", "/").split("/")[-1]

        if not original_filename:
            raise ValueError("Invalid filename.")

        if Path(original_filename).suffix.lower() != ".pdf":
            raise ValueError("Only PDF files are allowed.")

        # 2. Read and validate file size.
        content = file.file.read(MAX_FILE_SIZE + 1)

        if not content:
            raise ValueError("Uploaded file is empty.")

        if len(content) > MAX_FILE_SIZE:
            raise ValueError("File size cannot exceed 25 MB.")

        # 3. Validate actual PDF content.
        if not content.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF file.")

        # 4. Calculate SHA-256 checksum.
        checksum = hashlib.sha256(content).hexdigest()

        # 5. Check global duplicate.
        existing_document = db.scalar(
            select(Document).where(Document.checksum == checksum)
        )

        if existing_document:
            raise ValueError(
                "This document has already been uploaded."
            )

        # 6. Validate subject.
        subject = db.get(Subject, subject_id)

        if subject is None or not subject.is_active:
            raise ValueError("Subject does not exist or is inactive.")

        # 7. Generate UUID-based storage filename.
        document_id = uuid.uuid4()
        version_id = uuid.uuid4()

        storage_filename = f"{uuid.uuid4().hex}.pdf"

        STORAGE_DIR.mkdir(parents=True, exist_ok=True)

        saved_file_path = STORAGE_DIR / storage_filename

        # Store relative path in database.
        relative_file_path = (
            Path("storage") / "documents" / storage_filename
        ).as_posix()

        saved_file_path.write_bytes(content)

        # 8. Create document record.
        document = Document(
            id=document_id,
            title=title,
            description=description,
            subject_id=subject_id,
            uploaded_by=uploaded_by,
            file_path=relative_file_path,
            file_name=original_filename,
            file_type="pdf",
            file_size=len(content),
            checksum=checksum,
            status="pending",
            is_active=True,
        )

        db.add(document)
        db.flush()

        # 9. Create initial document version.
        version = DocumentVersion(
            id=version_id,
            document_id=document_id,
            version_number=1,
            file_path=relative_file_path,
            checksum=checksum,
            file_size=len(content),
            is_active=True,
        )

        db.add(version)
        db.flush()

        # 10. Create ingestion job.
        ingestion_job = IngestionJob(
            document_id=document_id,
            version_id=version_id,
            status="pending",
            stage="uploaded",
            retry_count=0,
        )

        db.add(ingestion_job)

        # 11. Commit all database records together.
        db.commit()

        db.refresh(document)
        db.refresh(version)
        db.refresh(ingestion_job)

        return {
            "document": document,
            "version": version,
            "ingestion_job": ingestion_job,
        }

    except Exception:
        db.rollback()

        if saved_file_path and saved_file_path.exists():
            saved_file_path.unlink()

        raise
