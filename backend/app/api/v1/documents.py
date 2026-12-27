from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.dependencies import get_current_admin
from app.crud.document import get_document_by_id
from app.crud.ingestion_job import get_ingestion_job_by_id
from app.db.database import get_db
from app.models.document import Document
from app.models.ingestion_job import IngestionJob
from app.models.subject import Subject
from app.models.user import User
from app.schemas.document_upload import DocumentUploadResponse
from app.services.document_ingestion import process_document_ingestion
from app.services.document_upload import upload_document


router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)


# --------------------------------------------------
# List active subjects for the upload form
# --------------------------------------------------

@router.get("/subjects")
def get_active_subjects_api(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    subjects = (
        db.query(Subject)
        .filter(Subject.is_active.is_(True))
        .order_by(Subject.name.asc())
        .all()
    )

    return {
        "subjects": [
            {
                "id": str(subject.id),
                "name": subject.name,
                "code": subject.code,
            }
            for subject in subjects
        ]
    }


# --------------------------------------------------
# List uploaded documents and latest ingestion status
# --------------------------------------------------

@router.get("/")
def get_documents_api(
    document_status: str | None = Query(
        default=None,
        alias="status",
    ),
    subject_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    query = (
        db.query(Document)
        .options(
            joinedload(Document.subject),
            selectinload(Document.ingestion_jobs),
        )
        .filter(Document.is_active.is_(True))
    )

    if document_status:
        query = query.filter(
            Document.status == document_status
        )

    if subject_id:
        query = query.filter(
            Document.subject_id == subject_id
        )

    documents = (
        query
        .order_by(Document.created_at.desc())
        .all()
    )

    serialized_documents = []

    for document in documents:

        latest_job = max(
            document.ingestion_jobs,
            key=lambda job: job.created_at,
            default=None,
        )

        serialized_documents.append({
            "id": str(document.id),
            "title": document.title,
            "file_name": document.file_name,
            "file_type": document.file_type,
            "file_size": document.file_size,
            "subject_id": str(document.subject_id),
            "subject_name": document.subject.name,
            "status": document.status,
            "total_pages": document.total_pages,
            "created_at": (
                document.created_at.isoformat()
                if document.created_at
                else None
            ),
            "ingestion_status": (
                latest_job.status
                if latest_job
                else document.status
            ),
            "ingestion_stage": (
                latest_job.stage
                if latest_job
                else None
            ),
            "ingestion_error": (
                latest_job.error_message
                if latest_job
                else None
            ),
            "retry_count": (
                latest_job.retry_count
                if latest_job
                else 0
            ),
        })

    return {
        "total": len(serialized_documents),
        "documents": serialized_documents,
    }


# --------------------------------------------------
# Upload PDF and process ingestion synchronously
# --------------------------------------------------

@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_document_api(
    file: UploadFile = File(...),
    title: str = Form(...),
    subject_id: UUID = Form(...),
    description: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    try:
        upload_result = upload_document(
            db=db,
            file=file,
            title=title,
            subject_id=subject_id,
            uploaded_by=current_user.id,
            description=description,
        )

        document = upload_result["document"]
        version = upload_result["version"]
        ingestion_job = upload_result["ingestion_job"]

        process_document_ingestion(
            db=db,
            document_id=document.id,
            version_id=version.id,
            job_id=ingestion_job.id,
        )

        document = get_document_by_id(
            db,
            document.id,
        )

        ingestion_job = get_ingestion_job_by_id(
            db,
            ingestion_job.id,
        )

        return DocumentUploadResponse(
            message="Document uploaded successfully",
            document_id=document.id,
            version_id=version.id,
            ingestion_job_id=ingestion_job.id,
            title=document.title,
            file_name=document.file_name,
            file_size=document.file_size,
            status=document.status,
            ingestion_status=ingestion_job.status,
            created_at=document.created_at,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "A document with identical content already exists, "
                "or a database constraint was violated."
            ),
        )

    finally:
        file.file.close()