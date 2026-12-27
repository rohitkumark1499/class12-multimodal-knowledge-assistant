
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document_chunk import DocumentChunk


def create_document_chunk(db: Session, chunk_data: dict):
    try:
        chunk = DocumentChunk(**chunk_data)
        db.add(chunk)
        db.commit()
        db.refresh(chunk)
        return chunk
    except Exception:
        db.rollback()
        raise


def get_document_chunk_by_id(db: Session, chunk_id):
    return db.get(DocumentChunk, chunk_id)


def get_chunks_by_document(db: Session, document_id):
    statement = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index)
    )
    return list(db.scalars(statement).all())


def get_chunks_by_version(db: Session, version_id):
    statement = (
        select(DocumentChunk)
        .where(DocumentChunk.version_id == version_id)
        .order_by(DocumentChunk.chunk_index)
    )
    return list(db.scalars(statement).all())


def update_document_chunk(db: Session, chunk_id, update_data: dict):
    chunk = get_document_chunk_by_id(db, chunk_id)

    if chunk is None:
        return None

    allowed_fields = [
        "chunk_text", "token_count", "page_number",
        "chapter_title", "section_title", "section_path",
        "source_order", "source_start_offset", "source_end_offset"
    ]

    try:
        for key, value in update_data.items():
            if key in allowed_fields:
                setattr(chunk, key, value)

        db.commit()
        db.refresh(chunk)
        return chunk
    except Exception:
        db.rollback()
        raise


def delete_document_chunk(db: Session, chunk_id):
    chunk = get_document_chunk_by_id(db, chunk_id)

    if chunk is None:
        return None

    try:
        db.delete(chunk)
        db.commit()
        return chunk
    except Exception:
        db.rollback()
        raise
