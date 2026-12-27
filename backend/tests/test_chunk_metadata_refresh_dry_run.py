
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from app.core.config import BACKEND_DIR
from app.db.database import SessionLocal
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.services.document_extraction import extract_pdf_document
from app.services.document_chunking import generate_document_chunks


DOCUMENTS = [
    {
        "name": "Animal Kingdom",
        "document_id": UUID("ae89359c-94f8-475b-9cbe-28e9f4f7b7a9"),
        "version_id": UUID("3fa01496-6871-4603-b3b2-131dd7a98ca2"),
    },
    {
        "name": "Coordination Compounds",
        "document_id": UUID("d393e841-23e7-4cf4-9dfd-05657fd32b22"),
        "version_id": UUID("c54c7868-9a3e-4e17-8fb0-646e8ee9f446"),
    },
]

CORE_FIELDS = [
    "chunk_index",
    "chunk_text",
    "token_count",
    "source_start_offset",
    "source_end_offset",
]

METADATA_FIELDS = [
    "page_number",
    "chapter_title",
    "section_title",
    "section_path",
    "source_order",
]


def resolve_pdf_path(file_path: str) -> Path:
    """Resolve the PDF path using the ingestion pipeline convention."""
    return (BACKEND_DIR / file_path).resolve()


def compare_chunks(existing, regenerated):
    """Compare stable chunk data and metadata without modifying records."""

    structural_differences = []
    metadata_differences = []

    if len(existing) != len(regenerated):
        structural_differences.append(
            f"Chunk count differs: existing={len(existing)}, "
            f"regenerated={len(regenerated)}"
        )

    comparison_count = min(len(existing), len(regenerated))

    for index in range(comparison_count):
        old = existing[index]
        new = regenerated[index]

        for field in CORE_FIELDS:
            old_value = getattr(old, field)
            new_value = new.get(field)

            if old_value != new_value:
                structural_differences.append(
                    f"Chunk {index}, field '{field}': "
                    f"existing={repr(old_value)[:180]}, "
                    f"regenerated={repr(new_value)[:180]}"
                )

        for field in METADATA_FIELDS:
            old_value = getattr(old, field)
            new_value = new.get(field)

            if old_value != new_value:
                metadata_differences.append({
                    "chunk_index": index,
                    "field": field,
                    "existing": old_value,
                    "regenerated": new_value,
                })

    return structural_differences, metadata_differences


def inspect_document(db, document_config):
    name = document_config["name"]
    document_id = document_config["document_id"]
    version_id = document_config["version_id"]

    print("\n" + "=" * 75)
    print(f"DOCUMENT: {name}")
    print("=" * 75)

    document = db.scalar(
        select(Document).where(Document.id == document_id)
    )

    if document is None:
        raise ValueError(f"Document not found: {name}")

    pdf_path = resolve_pdf_path(document.file_path)

    print(f"PDF path: {pdf_path}")
    print(f"PDF exists: {pdf_path.is_file()}")

    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)

    existing_chunks = list(
        db.scalars(
            select(DocumentChunk)
            .where(DocumentChunk.version_id == version_id)
            .order_by(DocumentChunk.chunk_index)
        ).all()
    )

    print(f"Existing PostgreSQL chunks: {len(existing_chunks)}")

    if not existing_chunks:
        raise ValueError(f"No existing chunks found for {name}")

    extraction_result = extract_pdf_document(pdf_path)

    regenerated_chunks = generate_document_chunks(
        extraction_result=extraction_result,
        document_id=document_id,
        version_id=version_id,
    )

    print(f"Regenerated chunks: {len(regenerated_chunks)}")

    structural_differences, metadata_differences = compare_chunks(
        existing_chunks,
        regenerated_chunks,
    )

    print("\nSTRUCTURAL COMPARISON")
    print("-" * 75)

    if structural_differences:
        print(f"FAILED: {len(structural_differences)} differences")

        for difference in structural_differences[:30]:
            print(f"  - {difference}")

        if len(structural_differences) > 30:
            print(
                f"  ... and "
                f"{len(structural_differences) - 30} more"
            )
    else:
        print("PASSED: All core chunk fields match exactly.")

    print("\nMETADATA COMPARISON")
    print("-" * 75)

    if not metadata_differences:
        print("No metadata differences found.")
    else:
        print(
            f"Metadata differences found: "
            f"{len(metadata_differences)}"
        )

        for difference in metadata_differences:
            print(
                f"Chunk {difference['chunk_index']} | "
                f"{difference['field']}"
            )
            print(f"  Existing:    {difference['existing']}")
            print(f"  Regenerated: {difference['regenerated']}")

    return {
        "name": name,
        "existing_count": len(existing_chunks),
        "regenerated_count": len(regenerated_chunks),
        "structural_passed": not structural_differences,
        "structural_difference_count": len(structural_differences),
        "metadata_difference_count": len(metadata_differences),
        "metadata_differences": metadata_differences,
    }


def main():
    db = SessionLocal()

    results = []

    try:
        for document_config in DOCUMENTS:
            result = inspect_document(db, document_config)
            results.append(result)

        print("\n" + "=" * 75)
        print("FINAL DRY-RUN SUMMARY")
        print("=" * 75)

        all_structural_checks_passed = True

        for result in results:
            passed = result["structural_passed"]

            print(f"\n{result['name']}")
            print(f"  Existing chunks:    {result['existing_count']}")
            print(f"  Regenerated chunks: {result['regenerated_count']}")
            print(f"  Structural check:   {'PASSED' if passed else 'FAILED'}")
            print(
                f"  Metadata differences: "
                f"{result['metadata_difference_count']}"
            )

            if not passed:
                all_structural_checks_passed = False

        print("\n" + "-" * 75)

        if all_structural_checks_passed:
            print("OVERALL RESULT: STRUCTURAL COMPARISON PASSED")
            print("Metadata refresh may be considered after reviewing differences.")
        else:
            print("OVERALL RESULT: STRUCTURAL COMPARISON FAILED")
            print("Do not update PostgreSQL or Qdrant.")

        print("\nDRY RUN ONLY: No database or Qdrant records were modified.")

    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    main()
