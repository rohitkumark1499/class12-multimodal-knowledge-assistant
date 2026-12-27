
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document


def create_document(db: Session, document_data: dict):
    try:
        document = Document(**document_data)
        db.add(document)
        db.commit()
        db.refresh(document)
        return document
    except Exception:
        db.rollback()
        raise


def get_document_by_id(db: Session, document_id):
    return db.get(Document, document_id)


def get_document_by_checksum(db: Session, checksum: str):
    statement = select(Document).where(Document.checksum == checksum)
    return db.scalar(statement)


def get_all_documents(db: Session):
    statement = select(Document).order_by(Document.created_at.desc())
    return list(db.scalars(statement).all())


def get_documents_by_subject(db: Session, subject_id):
    statement = (
        select(Document)
        .where(Document.subject_id == subject_id)
        .order_by(Document.created_at.desc())
    )
    return list(db.scalars(statement).all())


def get_documents_by_status(db: Session, status: str):
    statement = (
        select(Document)
        .where(Document.status == status)
        .order_by(Document.created_at.desc())
    )
    return list(db.scalars(statement).all())


def update_document(db: Session, document_id, update_data: dict):
    document = get_document_by_id(db, document_id)

    if document is None:
        return None

    allowed_fields = [
        "title", "description", "subject_id",
        "status", "total_pages", "is_active"
    ]

    try:
        for key, value in update_data.items():
            if key in allowed_fields:
                setattr(document, key, value)

        db.commit()
        db.refresh(document)
        return document
    except Exception:
        db.rollback()
        raise


def delete_document(db: Session, document_id):
    document = get_document_by_id(db, document_id)

    if document is None:
        return None

    try:
        db.delete(document)
        db.commit()
        return document
    except Exception:
        db.rollback()
        raise
