from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import SessionLocal
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.document_version import DocumentVersion
from app.services.embedding_service import get_embedding_service
from app.services.qdrant_service import (
    COLLECTION_NAME,
    get_qdrant_service,
)

def index_all_chunks() -> dict[str, Any]:
    """
    Generate embeddings for PostgreSQL document chunks
    and index them in the local Qdrant collection.

    PostgreSQL remains the source of truth.
    Existing qdrant_point_id values provide idempotent upserts.
    """

    db: Session = SessionLocal()

    embedding_service = get_embedding_service()
    qdrant_service = get_qdrant_service()

    batch_size = settings.embedding_batch_size

    total_chunks = 0
    indexed_chunks = 0
    batches_processed = 0

    try:
        # Ensure the collection exists and has the expected configuration.
        qdrant_service.create_collection()

        while True:
            rows = (
                db.query(DocumentChunk, Document.subject_id)
                .join(
                    Document,
                    DocumentChunk.document_id == Document.id,
                )
                .order_by(
                    DocumentChunk.created_at,
                    DocumentChunk.chunk_index,
                )
                .offset(total_chunks)
                .limit(batch_size)
                .all()
            )

            if not rows:
                break

            chunks = []
            chunk_texts = []

            for chunk, subject_id in rows:
                chunks.append(
                    {
                        "id": chunk.id,
                        "qdrant_point_id": chunk.qdrant_point_id,
                        "document_id": chunk.document_id,
                        "version_id": chunk.version_id,
                        "subject_id": subject_id,
                        "chunk_index": chunk.chunk_index,
                        "page_number": chunk.page_number,
                        "chapter_title": chunk.chapter_title,
                        "section_title": chunk.section_title,
                        "section_path": chunk.section_path,
                        "source_order": chunk.source_order,
                    }
                )

                chunk_texts.append(chunk.chunk_text)

            # Generate normalized document embeddings.
            embeddings = embedding_service.encode_documents(
                chunk_texts
            )

            # Convert NumPy array to a list of vectors.
            qdrant_service.upsert_points(
                chunks=chunks,
                embeddings=embeddings.tolist(),
            )

            batch_count = len(chunks)

            total_chunks += batch_count
            indexed_chunks += batch_count
            batches_processed += 1

            print(
                f"Indexed batch {batches_processed}: "
                f"{batch_count} chunks"
            )

        return {
            "collection_name": COLLECTION_NAME,
            "total_chunks": total_chunks,
            "indexed_chunks": indexed_chunks,
            "batches_processed": batches_processed,
            "batch_size": batch_size,
            "qdrant_point_count": (
                qdrant_service.get_collection_count()
            ),
        }

    finally:
        db.close()



def index_document_chunks(
    db: Session,
    document_id: UUID,
    version_id: UUID,
) -> dict[str, Any]:

    document = db.get(Document, document_id)

    if document is None:
        raise ValueError("Document not found.")

    version = db.get(DocumentVersion, version_id)

    if version is None or version.document_id != document_id:
        raise ValueError(
            "Document version does not belong to this document."
        )

    if document.subject_id is None:
        raise ValueError("Document subject is missing.")

    statement = (
        select(DocumentChunk)
        .where(
            DocumentChunk.document_id == document_id,
            DocumentChunk.version_id == version_id,
        )
        .order_by(DocumentChunk.chunk_index)
    )

    chunks = list(db.scalars(statement).all())

    if not chunks:
        raise ValueError("No chunks found for vector indexing.")

    for chunk in chunks:
        if chunk.qdrant_point_id is None:
            raise ValueError(
                f"Missing Qdrant point ID for chunk {chunk.id}."
            )

    embedding_service = get_embedding_service()
    qdrant_service = get_qdrant_service()

    batch_size = settings.embedding_batch_size

    if batch_size <= 0:
        raise ValueError("Invalid embedding batch size.")

    qdrant_service.create_collection()

    indexed_chunks = 0
    batches_processed = 0

    for start in range(0, len(chunks), batch_size):

        batch = chunks[start:start + batch_size]

        embeddings = embedding_service.encode_documents(
            [chunk.chunk_text for chunk in batch]
        )

        qdrant_chunks = [
            {
                "id": chunk.id,
                "qdrant_point_id": chunk.qdrant_point_id,
                "document_id": chunk.document_id,
                "version_id": chunk.version_id,
                "subject_id": document.subject_id,
                "chunk_index": chunk.chunk_index,
                "page_number": chunk.page_number,
                "chapter_title": chunk.chapter_title,
                "section_title": chunk.section_title,
                "section_path": chunk.section_path,
                "source_order": chunk.source_order,
            }
            for chunk in batch
        ]

        qdrant_service.upsert_points(
            chunks=qdrant_chunks,
            embeddings=embeddings.tolist(),
        )

        indexed_chunks += len(batch)
        batches_processed += 1

    return {
        "collection": qdrant_service.collection_name,
        "document_id": str(document_id),
        "version_id": str(version_id),
        "total_chunks": len(chunks),
        "indexed_chunks": indexed_chunks,
        "batches_processed": batches_processed,
        "batch_size": batch_size,
        "qdrant_point_count": qdrant_service.get_collection_count(),
    }

