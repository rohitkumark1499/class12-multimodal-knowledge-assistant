
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.subject import Subject
from app.services.embedding_service import get_embedding_service
from app.services.qdrant_service import get_qdrant_service


def retrieve_relevant_chunks(
    db: Session,
    query: str,
    top_k: int = 5,
    subject_ids: list[uuid.UUID | str] | None = None,
) -> list[dict[str, Any]]:
    """
    Retrieve relevant chunks using vector similarity.

    Retrieval modes:
    - No subject IDs: search across all active subjects.
    - One subject ID: search only that subject.
    - Multiple subject IDs: perform balanced retrieval.

    For balanced retrieval:
    1. Search each requested subject independently.
    2. Apply an initial per-subject quota.
    3. Fill unused slots from remaining eligible results.
    4. Merge and rank the final results by similarity.

    Qdrant performs vector similarity search.
    PostgreSQL supplies original chunk text and metadata.

    Only chunks belonging to active subjects and active,
    completed documents are returned.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query cannot be empty.")

    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
        raise ValueError("top_k must be a positive integer.")

    normalized_subject_ids = None

    # Step 1: Validate and normalize subject IDs.
    if subject_ids is not None:
        if not subject_ids:
            raise ValueError(
                "subject_ids cannot be an empty list. "
                "Pass None for unfiltered retrieval."
            )

        try:
            normalized_subject_ids = list(
                dict.fromkeys(
                    uuid.UUID(str(subject_id))
                    for subject_id in subject_ids
                )
            )
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError(
                "One or more subject IDs are invalid UUIDs."
            ) from exc

        # Only active subjects are eligible for retrieval.
        active_subject_ids = {
            subject.id
            for subject in (
                db.query(Subject)
                .filter(
                    Subject.id.in_(normalized_subject_ids),
                    Subject.is_active.is_(True),
                )
                .all()
            )
        }

        if active_subject_ids != set(normalized_subject_ids):
            raise ValueError(
                "One or more subject IDs do not exist "
                "or are inactive."
            )

    # Step 2: Generate query embedding.
    embedding_service = get_embedding_service()

    query_embedding = embedding_service.encode_query(
        query.strip()
    ).tolist()

    # Step 3: Search Qdrant.
    qdrant_service = get_qdrant_service()

    scores_by_chunk_id: dict[str, float] = {}

    if normalized_subject_ids is not None and len(normalized_subject_ids) > 1:
        # Balanced multi-subject retrieval.
        #
        # Search each subject independently. Requesting top_k
        # candidates per subject gives us additional candidates
        # for filling unused quota slots later.

        for subject_id in normalized_subject_ids:
            subject_results = qdrant_service.search(
                query_embedding=query_embedding,
                limit=top_k,
                subject_ids=[str(subject_id)],
            )

            for result in subject_results:
                payload = result.payload or {}
                chunk_id = payload.get("chunk_id")

                if not chunk_id:
                    continue

                chunk_id = str(chunk_id)
                scores_by_chunk_id[chunk_id] = float(result.score)

    else:
        # Existing behavior for unfiltered or single-subject retrieval.
        qdrant_subject_ids = (
            [str(subject_id) for subject_id in normalized_subject_ids]
            if normalized_subject_ids is not None
            else None
        )

        search_results = qdrant_service.search(
            query_embedding=query_embedding,
            limit=top_k,
            subject_ids=qdrant_subject_ids,
        )

        for result in search_results:
            payload = result.payload or {}
            chunk_id = payload.get("chunk_id")

            if not chunk_id:
                continue

            scores_by_chunk_id[str(chunk_id)] = float(result.score)

    if not scores_by_chunk_id:
        return []

    # Step 4: Fetch original text and metadata from PostgreSQL.
    query_rows = (
        db.query(
            DocumentChunk,
            Document,
            Subject.name,
        )
        .join(
            Document,
            DocumentChunk.document_id == Document.id,
        )
        .join(
            Subject,
            Document.subject_id == Subject.id,
        )
        .filter(
            DocumentChunk.id.in_(list(scores_by_chunk_id)),
            Document.status == "completed",
            Document.is_active.is_(True),
            Subject.is_active.is_(True),
        )
    )

    if normalized_subject_ids is not None:
        query_rows = query_rows.filter(
            Document.subject_id.in_(normalized_subject_ids)
        )

    rows = query_rows.all()

    chunks_by_id = {
        str(chunk.id): (chunk, document, subject_name)
        for chunk, document, subject_name in rows
    }

    # Ignore stale Qdrant points that have no eligible
    # corresponding PostgreSQL record.
    eligible_ids = set(chunks_by_id)

    # Step 5: Select final results.
    if normalized_subject_ids is not None and len(normalized_subject_ids) > 1:
        # Allocate the requested top_k as evenly as possible.
        subject_count = len(normalized_subject_ids)
        base_quota, remainder = divmod(top_k, subject_count)

        quotas = {
            str(subject_id): (
                base_quota + (1 if index < remainder else 0)
            )
            for index, subject_id in enumerate(normalized_subject_ids)
        }

        candidates_by_subject: dict[str, list[str]] = {
            str(subject_id): []
            for subject_id in normalized_subject_ids
        }

        for chunk_id in eligible_ids:
            chunk, document, _ = chunks_by_id[chunk_id]
            subject_id = str(document.subject_id)

            if subject_id in candidates_by_subject:
                candidates_by_subject[subject_id].append(chunk_id)

        # Rank each subject's candidates independently.
        for subject_id in candidates_by_subject:
            candidates_by_subject[subject_id].sort(
                key=lambda chunk_id: scores_by_chunk_id[chunk_id],
                reverse=True,
            )

        selected_ids: list[str] = []
        selected_set: set[str] = set()

        # First pass: satisfy each subject's quota.
        for subject_id in normalized_subject_ids:
            subject_key = str(subject_id)
            quota = quotas[subject_key]

            for chunk_id in candidates_by_subject[subject_key][:quota]:
                if chunk_id not in selected_set:
                    selected_ids.append(chunk_id)
                    selected_set.add(chunk_id)

        # Second pass: fill unused slots from remaining
        # candidates across all requested subjects.
        remaining_ids = [
            chunk_id
            for chunk_id in eligible_ids
            if chunk_id not in selected_set
        ]

        remaining_ids.sort(
            key=lambda chunk_id: scores_by_chunk_id[chunk_id],
            reverse=True,
        )

        slots_remaining = top_k - len(selected_ids)

        selected_ids.extend(remaining_ids[:slots_remaining])

    else:
        # Preserve normal global ranking for unfiltered
        # and single-subject retrieval.
        selected_ids = sorted(
            eligible_ids,
            key=lambda chunk_id: scores_by_chunk_id[chunk_id],
            reverse=True,
        )[:top_k]

    # Step 6: Build the response in descending similarity order.
    selected_ids.sort(
        key=lambda chunk_id: scores_by_chunk_id[chunk_id],
        reverse=True,
    )

    retrieved_chunks = []

    for chunk_id in selected_ids:
        chunk, document, subject_name = chunks_by_id[chunk_id]

        retrieved_chunks.append(
            {
                "chunk_id": str(chunk.id),
                "qdrant_point_id": str(chunk.qdrant_point_id),
                "document_id": str(chunk.document_id),
                "version_id": str(chunk.version_id),
                "subject_id": str(document.subject_id),
                "subject_name": subject_name,

                # Original content from PostgreSQL.
                "chunk_text": chunk.chunk_text,

                # Document information.
                "document_title": document.title,
                "file_name": document.file_name,

                # Citation metadata.
                "page_number": chunk.page_number,
                "chapter_title": chunk.chapter_title,
                "section_title": chunk.section_title,
                "section_path": chunk.section_path,
                "source_order": chunk.source_order,

                # Exact source character offsets.
                "source_start_offset": chunk.source_start_offset,
                "source_end_offset": chunk.source_end_offset,

                # Qdrant similarity score.
                "similarity_score": scores_by_chunk_id[chunk_id],
            }
        )

    return retrieved_chunks
