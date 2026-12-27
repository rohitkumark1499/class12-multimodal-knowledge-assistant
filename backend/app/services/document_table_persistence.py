from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.crud.extracted_table import (
    create_extracted_table,
    get_tables_by_version,
)
from app.services.document_table_extraction import extract_pdf_tables


def persist_document_tables(
    db: Session,
    document_id: UUID,
    version_id: UUID,
    pdf_path: str | Path,
) -> dict[str, Any]:
    """
    Extract PDF tables and persist them against a document version.

    Existing tables for the version are skipped. The existing table
    extraction implementation is not modified.
    """

    extraction_result = extract_pdf_tables(pdf_path)

    extracted_tables = extraction_result.get("tables", [])

    existing_tables = get_tables_by_version(db, version_id)

    existing_indexes = {
        table.table_index for table in existing_tables
    }

    persisted_tables = []
    skipped_count = 0

    for extracted_table in extracted_tables:
        table_index = extracted_table["table_index"]

        if table_index in existing_indexes:
            skipped_count += 1
            continue

        table_content = {
            "raw_rows": extracted_table.get("raw_rows", []),
            "headers": extracted_table.get("headers", []),
            "rows": extracted_table.get("rows", []),
            "table_content": extracted_table.get("table_content", ""),
            "text": extracted_table.get("text", ""),
            "reconstruction_used": extracted_table.get(
                "reconstruction_used", False
            ),
            "bounding_box": extracted_table.get("bounding_box"),
        }

        table_record = create_extracted_table(
            db,
            {
                "document_id": document_id,
                "version_id": version_id,
                "page_number": extracted_table.get("page_number"),
                "table_index": table_index,
                "table_title": None,
                "table_content": table_content,
                "source_order": extracted_table.get("source_order"),
            },
        )

        persisted_tables.append(table_record)
        existing_indexes.add(table_index)

    return {
        "metadata": extraction_result.get("metadata", {}),
        "extracted_count": len(extracted_tables),
        "persisted_count": len(persisted_tables),
        "skipped_count": skipped_count,
        "tables": persisted_tables,
    }