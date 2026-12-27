
import uuid

import tiktoken
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.core.config import settings
from app.models.document_chunk import DocumentChunk


def build_source_text(records: list[dict]) -> tuple[str, list[dict]]:
    """
    Build deterministic document text from extraction records.

    Offsets refer to this exact normalized text representation,
    not to raw PDF bytes or original PDF coordinates.
    """

    if not records:
        raise ValueError("No extraction records supplied.")

    ordered_records = sorted(
        records,
        key=lambda record: record["source_order"],
    )

    text_parts = []
    source_map = []
    current_offset = 0

    for record in ordered_records:
        record_text = record.get("text", "").strip()

        if not record_text:
            continue

        if text_parts:
            separator = "\n\n"
            text_parts.append(separator)
            current_offset += len(separator)

        start_offset = current_offset
        end_offset = start_offset + len(record_text)

        text_parts.append(record_text)

        source_map.append({
            "start": start_offset,
            "end": end_offset,
            "page_number": record.get("page_number"),
            "source_order": record.get("source_order"),
            "chapter_title": record.get("chapter_title"),
            "section_title": record.get("section_title"),
            "section_path": record.get("section_path"),
        })

        current_offset = end_offset

    source_text = "".join(text_parts)

    if not source_text.strip():
        raise ValueError("No extractable text found.")

    return source_text, source_map


def find_source_metadata(
    start_offset: int,
    source_map: list[dict],
) -> dict:
    """Find metadata for the record containing the chunk's first character."""

    for record in source_map:
        if record["start"] <= start_offset < record["end"]:
            return record

    return {}


def generate_document_chunks(
    extraction_result: dict,
    document_id: uuid.UUID,
    version_id: uuid.UUID,
) -> list[dict]:
    """
    Generate token-aware chunks while preserving exact source excerpts.

    Chunk offsets reference the deterministic source_text returned
    internally by build_source_text().
    """

    records = extraction_result.get("records", [])

    if not records:
        raise ValueError("Extraction result contains no records.")

    chunk_size = settings.chunk_size_tokens
    overlap = settings.chunk_overlap_tokens

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Chunk overlap must be non-negative and smaller than chunk size."
        )

    encoding = tiktoken.get_encoding(settings.tokenizer_name)

    source_text, source_map = build_source_text(records)

    tokens = encoding.encode(source_text)

    if not tokens:
        raise ValueError("Source text produced no tokens.")

    _, token_offsets = encoding.decode_with_offsets(tokens)
    
    chunks = []
    chunk_index = 0
    start_token = 0

    while start_token < len(tokens):
        end_token = min(
            start_token + chunk_size,
            len(tokens),
        )

        # Convert token boundaries into exact character boundaries.

        char_start = token_offsets[start_token]

        if end_token < len(tokens):
            char_end = token_offsets[end_token]
        else:
            char_end = len(source_text)

        chunk_text = source_text[char_start:char_end]
        token_count = end_token - start_token

        if not chunk_text.strip():
            raise ValueError(
                f"Generated empty chunk at index {chunk_index}."
            )

        metadata = find_source_metadata(
            char_start,
            source_map,
        )

        chunk_data = {
            "document_id": document_id,
            "version_id": version_id,
            "chunk_index": chunk_index,
            "chunk_text": chunk_text,
            "token_count": token_count,
            "page_number": metadata.get("page_number"),
            "chapter_title": metadata.get("chapter_title"),
            "section_title": metadata.get("section_title"),
            "section_path": metadata.get("section_path"),
            "source_order": metadata.get("source_order"),
            "source_start_offset": char_start,
            "source_end_offset": char_end,
            "qdrant_point_id": uuid.uuid4(),
        }

        chunks.append(chunk_data)

        chunk_index += 1

        if end_token == len(tokens):
            break

        start_token = end_token - overlap

    return chunks


def save_document_chunks(
    db: Session,
    chunks: list[dict],
) -> list[DocumentChunk]:
    """
    Persist all generated chunks in a single transaction.

    Prevents duplicate persistence for an already-processed version.
    """

    if not chunks:
        raise ValueError("No chunks supplied for database persistence.")

    document_ids = {chunk["document_id"] for chunk in chunks}
    version_ids = {chunk["version_id"] for chunk in chunks}

    if len(document_ids) != 1 or len(version_ids) != 1:
        raise ValueError(
            "All chunks must belong to the same document and version."
        )

    chunk_indexes = [chunk["chunk_index"] for chunk in chunks]

    if len(chunk_indexes) != len(set(chunk_indexes)):
        raise ValueError("Duplicate chunk indexes found in input.")

    document_id = next(iter(document_ids))
    version_id = next(iter(version_ids))

    try:
        existing_chunk = db.scalar(
            select(DocumentChunk.id)
            .where(DocumentChunk.version_id == version_id)
            .limit(1)
        )

        if existing_chunk is not None:
            raise ValueError(
                "Chunks already exist for this document version."
            )

        chunk_objects = [
            DocumentChunk(**chunk_data)
            for chunk_data in chunks
        ]

        db.add_all(chunk_objects)
        db.flush()
        db.commit()

        for chunk in chunk_objects:
            db.refresh(chunk)

        return chunk_objects

    except Exception:
        db.rollback()
        raise
    
