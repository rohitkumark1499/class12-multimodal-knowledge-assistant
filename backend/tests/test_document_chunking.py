
import uuid
import tiktoken

from app.core.config import settings
from app.services.document_extraction import extract_pdf_document
from app.services.document_chunking import (
    build_source_text,
    generate_document_chunks,
    save_document_chunks,
)
from app.db.database import SessionLocal
from app.crud.document_chunk import get_chunks_by_version


PDF_PATH = "storage/documents/cebf592b5d974baba9b0e1fb344fe3b6.pdf"

DOCUMENT_ID = uuid.UUID("65ef51c7-8840-4da4-b5b9-3659a13da794")
VERSION_ID = uuid.UUID("cb4454be-ca80-4402-8fae-55c0179c7e95")


def check(name, condition):
    if not condition:
        raise AssertionError(f"FAILED: {name}")

    print(f"PASSED: {name}")


def test_chunk_persistence(chunks):
    print("\nDATABASE CHUNK PERSISTENCE VALIDATION")
    print("=====================================")

    db = SessionLocal()

    try:
        # Protect existing database records.
        existing_chunks = get_chunks_by_version(db, VERSION_ID)

        if existing_chunks:
            raise RuntimeError(
                f"Found {len(existing_chunks)} existing chunks "
                "for this version. Stopping to protect existing data."
            )

        # First insertion.
        saved_chunks = save_document_chunks(db, chunks)

        check(
            "All generated chunks saved",
            len(saved_chunks) == len(chunks),
        )

        # Retrieve persisted records.
        stored_chunks = get_chunks_by_version(db, VERSION_ID)

        check(
            "All chunks retrievable from PostgreSQL",
            len(stored_chunks) == len(chunks),
        )

        check(
            "Correct document IDs stored",
            all(
                chunk.document_id == DOCUMENT_ID
                for chunk in stored_chunks
            ),
        )

        check(
            "Correct version IDs stored",
            all(
                chunk.version_id == VERSION_ID
                for chunk in stored_chunks
            ),
        )

        check(
            "Sequential chunk indexes stored",
            [chunk.chunk_index for chunk in stored_chunks]
            == list(range(len(chunks))),
        )

        check(
            "Chunk text preserved",
            all(
                stored.chunk_text == generated["chunk_text"]
                for stored, generated in zip(stored_chunks, chunks)
            ),
        )

        check(
            "Token counts preserved",
            all(
                stored.token_count == generated["token_count"]
                for stored, generated in zip(stored_chunks, chunks)
            ),
        )

        check(
            "Page numbers preserved",
            all(
                stored.page_number == generated["page_number"]
                for stored, generated in zip(stored_chunks, chunks)
            ),
        )

        check(
            "Chapter titles preserved",
            all(
                stored.chapter_title == generated["chapter_title"]
                for stored, generated in zip(stored_chunks, chunks)
            ),
        )

        check(
            "Section metadata preserved",
            all(
                stored.section_title == generated["section_title"]
                and stored.section_path == generated["section_path"]
                for stored, generated in zip(stored_chunks, chunks)
            ),
        )

        check(
            "Source order preserved",
            all(
                stored.source_order == generated["source_order"]
                for stored, generated in zip(stored_chunks, chunks)
            ),
        )

        check(
            "Source offsets preserved",
            all(
                stored.source_start_offset
                == generated["source_start_offset"]
                and stored.source_end_offset
                == generated["source_end_offset"]
                for stored, generated in zip(stored_chunks, chunks)
            ),
        )

        check(
            "Qdrant point IDs preserved",
            all(
                stored.qdrant_point_id == generated["qdrant_point_id"]
                for stored, generated in zip(stored_chunks, chunks)
            ),
        )

        # Test duplicate insertion protection.
        duplicate_rejected = False

        try:
            save_document_chunks(db, chunks)

        except ValueError as exc:
            duplicate_rejected = (
                "already exist" in str(exc).lower()
            )

        check(
            "Duplicate persistence attempt rejected",
            duplicate_rejected,
        )

        # Confirm original records remain unchanged.
        chunks_after_retry = get_chunks_by_version(db, VERSION_ID)

        check(
            "Original database records remain unchanged",
            len(chunks_after_retry) == len(chunks),
        )

        print("\nDATABASE PERSISTENCE SUMMARY")
        print("============================")
        print("Saved chunks:", len(saved_chunks))
        print("Stored chunks:", len(stored_chunks))
        print("Duplicate retry:", "Rejected")

    finally:
        db.close()


def main():
    print("\nDOCUMENT CHUNKING VALIDATION")
    print("============================")

    extraction = extract_pdf_document(PDF_PATH)

    source_text, source_map = build_source_text(
        extraction["records"]
    )

    chunks = generate_document_chunks(
        extraction_result=extraction,
        document_id=DOCUMENT_ID,
        version_id=VERSION_ID,
    )

    check("Chunks generated", len(chunks) > 0)

    check(
        "All chunks have text",
        all(chunk["chunk_text"].strip() for chunk in chunks),
    )

    check(
        "All chunks within token limit",
        all(
            chunk["token_count"] <= settings.chunk_size_tokens
            for chunk in chunks
        ),
    )

    check(
        "All chunks have positive token counts",
        all(chunk["token_count"] > 0 for chunk in chunks),
    )

    check(
        "Document IDs preserved",
        all(chunk["document_id"] == DOCUMENT_ID for chunk in chunks),
    )

    check(
        "Version IDs preserved",
        all(chunk["version_id"] == VERSION_ID for chunk in chunks),
    )

    check(
        "Sequential chunk indexes",
        [chunk["chunk_index"] for chunk in chunks]
        == list(range(len(chunks))),
    )

    check(
        "Unique Qdrant point IDs",
        len({chunk["qdrant_point_id"] for chunk in chunks})
        == len(chunks),
    )

    check(
        "Valid source offsets",
        all(
            0 <= chunk["source_start_offset"]
            < chunk["source_end_offset"]
            <= len(source_text)
            for chunk in chunks
        ),
    )

    check(
        "Exact source excerpt matches",
        all(
            source_text[
                chunk["source_start_offset"]:
                chunk["source_end_offset"]
            ] == chunk["chunk_text"]
            for chunk in chunks
        ),
    )

    check(
        "Valid page numbers",
        all(
            chunk["page_number"] is not None
            and 1 <= chunk["page_number"]
            <= extraction["metadata"]["page_count"]
            for chunk in chunks
        ),
    )

    check(
        "Valid source order",
        all(chunk["source_order"] is not None for chunk in chunks),
    )

    print("\nCHUNK SUMMARY")
    print("=============")
    print("PDF:", extraction["metadata"]["file_name"])
    print("Pages:", extraction["metadata"]["page_count"])
    print("Extraction records:", len(extraction["records"]))
    print("Source characters:", len(source_text))
    print("Source map records:", len(source_map))
    print("Generated chunks:", len(chunks))

    print("\nFIRST THREE CHUNKS")
    print("==================")

    for chunk in chunks[:3]:
        print("\nChunk index:", chunk["chunk_index"])
        print("Tokens:", chunk["token_count"])
        print("Page:", chunk["page_number"])
        print("Source order:", chunk["source_order"])
        print(
            "Offsets:",
            chunk["source_start_offset"],
            "-",
            chunk["source_end_offset"],
        )
        print("Text preview:", repr(chunk["chunk_text"][:200]))

    encoding = tiktoken.get_encoding(settings.tokenizer_name)

    # Verify actual token counts after decoding chunk text.
    actual_token_counts = [
        len(encoding.encode(chunk["chunk_text"]))
        for chunk in chunks
    ]

    check(
        "Actual token counts within configured limit",
        all(
            count <= settings.chunk_size_tokens
            for count in actual_token_counts
        ),
    )

    # Verify overlap between consecutive chunks.
    overlap_results = []

    for previous, current in zip(chunks, chunks[1:]):
        previous_tokens = encoding.encode(previous["chunk_text"])
        current_tokens = encoding.encode(current["chunk_text"])

        overlap_size = min(
            settings.chunk_overlap_tokens,
            len(previous_tokens),
            len(current_tokens),
        )

        overlap_results.append(
            previous_tokens[-overlap_size:]
            == current_tokens[:overlap_size]
        )

    check(
        "Configured token overlap between consecutive chunks",
        all(overlap_results),
    )

    # Persist and validate chunks in PostgreSQL.
    test_chunk_persistence(chunks)

    print("\nALL VALIDATIONS PASSED")


if __name__ == "__main__":
    main()
