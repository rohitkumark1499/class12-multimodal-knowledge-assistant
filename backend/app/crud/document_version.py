
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document_version import DocumentVersion


def create_document_version(db: Session, version_data: dict):
    try:
        version = DocumentVersion(**version_data)
        db.add(version)
        db.commit()
        db.refresh(version)
        return version
    except Exception:
        db.rollback()
        raise


def get_document_version_by_id(db: Session, version_id):
    return db.get(DocumentVersion, version_id)


def get_versions_by_document(db: Session, document_id):
    statement = (
        select(DocumentVersion)
        .where(DocumentVersion.document_id == document_id)
        .order_by(DocumentVersion.version_number.desc())
    )
    return list(db.scalars(statement).all())


def get_active_version(db: Session, document_id):
    statement = select(DocumentVersion).where(
        DocumentVersion.document_id == document_id,
        DocumentVersion.is_active.is_(True)
    )
    return db.scalar(statement)


def update_document_version(db: Session, version_id, update_data: dict):
    version = get_document_version_by_id(db, version_id)

    if version is None:
        return None

    allowed_fields = ["is_active", "total_pages"]

    try:
        for key, value in update_data.items():
            if key in allowed_fields:
                setattr(version, key, value)

        db.commit()
        db.refresh(version)
        return version
    except Exception:
        db.rollback()
        raise


def delete_document_version(db: Session, version_id):
    version = get_document_version_by_id(db, version_id)

    if version is None:
        return None

    try:
        db.delete(version)
        db.commit()
        return version
    except Exception:
        db.rollback()
        raise
