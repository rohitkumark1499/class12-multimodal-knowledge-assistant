
from collections import Counter
from pathlib import Path

from sqlalchemy import bindparam, text
from qdrant_client.models import Filter, FieldCondition, MatchValue

from app.db.database import SessionLocal
from app.services.qdrant_service import get_qdrant_service
import sys
from datetime import datetime


# ============================================================
# CONFIGURATION
# ============================================================

BACKEND_DIR = Path(__file__).resolve().parents[1]
SCHEMA_NAME = "cka"

TARGET_DOCUMENTS = {
    "Animal Kingdom.pdf": {
        "document_id": "ae89359c-94f8-475b-9cbe-28e9f4f7b7a9",
        "version_id": "3fa01496-6871-4603-b3b2-131dd7a98ca2",
    },
    "Coordination Compounds.pdf": {
        "document_id": "d393e841-23e7-4cf4-9dfd-05657fd32b22",
        "version_id": "c54c7868-9a3e-4e17-8fb0-646e8ee9f446",
    },
}

TARGET_DOCUMENT_IDS = [
    item["document_id"] for item in TARGET_DOCUMENTS.values()
]


# ============================================================
# HELPERS
# ============================================================

def print_section(title: str) -> None:
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def resolve_file_path(file_path):
    if not file_path:
        return None

    path = Path(file_path)

    if path.is_absolute():
        return path

    return (BACKEND_DIR / path).resolve()


def get_table_columns(db, table_name):
    statement = text("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = :schema_name
          AND table_name = :table_name
        ORDER BY ordinal_position
    """)

    return [
        row[0]
        for row in db.execute(
            statement,
            {
                "schema_name": SCHEMA_NAME,
                "table_name": table_name,
            },
        ).all()
    ]


def fetch_target_records(db, table_name):
    """
    Fetch all columns without assuming optional column names.
    Table names are fixed constants defined in this script.
    """
    statement = text(
        f"""
        SELECT *
        FROM {SCHEMA_NAME}.{table_name}
        WHERE document_id IN :document_ids
        """
    ).bindparams(
        bindparam("document_ids", expanding=True)
    )

    return [
        dict(row)
        for row in db.execute(
            statement,
            {"document_ids": TARGET_DOCUMENT_IDS},
        ).mappings().all()
    ]


def print_records(records):
    for record in records:
        print(record)

    print(f"\nTotal records: {len(records)}")


def print_file_inventory(file_records):
    resolved_records = []
    path_counter = Counter()

    for record in file_records:
        original_path = record.get("file_path")

        if not original_path:
            continue

        resolved_path = resolve_file_path(original_path)

        if resolved_path is None:
            continue

        path_counter[str(resolved_path)] += 1

        exists = resolved_path.is_file()
        size = resolved_path.stat().st_size if exists else None

        resolved_records.append(resolved_path)

        print("\nFile:")
        print(f"  Database path : {original_path}")
        print(f"  Resolved path : {resolved_path}")
        print(f"  Exists        : {exists}")
        print(f"  Size (bytes)  : {size}")
        print(f"  Record ID     : {record.get('id')}")
        print(f"  File name     : {record.get('file_name')}")
        print(f"  Asset type    : {record.get('asset_type')}")

    print(f"\nTotal file references: {len(resolved_records)}")

    print("\nDuplicate/shared file paths:")

    shared_paths = {
        path: count
        for path, count in path_counter.items()
        if count > 1
    }

    if shared_paths:
        for path, count in shared_paths.items():
            print(f"  {count} references: {path}")
    else:
        print("  None found.")


# ============================================================
# MAIN
# ============================================================

def main():
    db = SessionLocal()
    qdrant_service = None

    try:
        # ----------------------------------------------------
        # 1. Inspect actual table columns
        # ----------------------------------------------------

        print_section("1. ACTUAL DATABASE SCHEMA")

        tables_to_inspect = [
            "documents",
            "document_versions",
            "document_assets",
            "document_chunks",
            "extracted_tables",
            "ingestion_jobs",
        ]

        for table_name in tables_to_inspect:
            columns = get_table_columns(db, table_name)

            print(f"\n{SCHEMA_NAME}.{table_name}")
            print(", ".join(columns))

            if not columns:
                raise RuntimeError(
                    f"Table {SCHEMA_NAME}.{table_name} was not found."
                )

        # ----------------------------------------------------
        # 2. Target documents
        # ----------------------------------------------------

        print_section("2. TARGET DOCUMENTS")

        document_statement = text("""
            SELECT *
            FROM cka.documents
            WHERE id IN :document_ids
        """).bindparams(
            bindparam("document_ids", expanding=True)
        )

        documents = [
            dict(row)
            for row in db.execute(
                document_statement,
                {"document_ids": TARGET_DOCUMENT_IDS},
            ).mappings().all()
        ]

        print_records(documents)

        if len(documents) != len(TARGET_DOCUMENTS):
            raise RuntimeError(
                f"Expected {len(TARGET_DOCUMENTS)} documents, "
                f"but found {len(documents)}."
            )

        # ----------------------------------------------------
        # 3. Document versions
        # ----------------------------------------------------

        print_section("3. DOCUMENT VERSIONS")

        version_statement = text("""
            SELECT *
            FROM cka.document_versions
            WHERE document_id IN :document_ids
            ORDER BY document_id
        """).bindparams(
            bindparam("document_ids", expanding=True)
        )

        versions = [
            dict(row)
            for row in db.execute(
                version_statement,
                {"document_ids": TARGET_DOCUMENT_IDS},
            ).mappings().all()
        ]

        print_records(versions)

        # ----------------------------------------------------
        # 4. Related database counts
        # ----------------------------------------------------

        print_section("4. RELATED DATABASE RECORD COUNTS")

        related_tables = [
            "document_assets",
            "document_chunks",
            "document_versions",
            "extracted_tables",
            "ingestion_jobs",
        ]

        total_related_records = 0

        for table_name in related_tables:
            columns = get_table_columns(db, table_name)

            if "document_id" not in columns:
                print(
                    f"{table_name}: skipped "
                    "(document_id column not present)"
                )
                continue

            statement = text(
                f"""
                SELECT COUNT(*)
                FROM {SCHEMA_NAME}.{table_name}
                WHERE document_id IN :document_ids
                """
            ).bindparams(
                bindparam("document_ids", expanding=True)
            )

            count = db.execute(
                statement,
                {"document_ids": TARGET_DOCUMENT_IDS},
            ).scalar_one()

            total_related_records += count

            print(f"{table_name}: {count}")

        print("-" * 40)
        print(f"Total related records: {total_related_records}")

        # ----------------------------------------------------
        # 5. Foreign-key relationships
        # ----------------------------------------------------

        print_section("5. FOREIGN-KEY RELATIONSHIPS")

        fk_statement = text("""
            SELECT
                tc.table_name,
                kcu.column_name,
                ccu.table_name AS referenced_table,
                ccu.column_name AS referenced_column,
                tc.constraint_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
                AND tc.constraint_schema = kcu.constraint_schema
            JOIN information_schema.constraint_column_usage ccu
                ON ccu.constraint_name = tc.constraint_name
                AND ccu.constraint_schema = tc.constraint_schema
            WHERE tc.constraint_type = 'FOREIGN KEY'
              AND tc.constraint_schema = :schema_name
              AND (
                    tc.table_name IN (
                        'documents',
                        'document_versions',
                        'document_chunks',
                        'document_assets',
                        'extracted_tables',
                        'ingestion_jobs'
                    )
                    OR ccu.table_name IN (
                        'documents',
                        'document_versions'
                    )
              )
            ORDER BY tc.table_name, kcu.column_name
        """)

        foreign_keys = db.execute(
            fk_statement,
            {"schema_name": SCHEMA_NAME},
        ).mappings().all()

        print_records([dict(row) for row in foreign_keys])

        # ----------------------------------------------------
        # 6. Document assets
        # ----------------------------------------------------

        print_section("6. DOCUMENT ASSET INVENTORY")

        assets = fetch_target_records(db, "document_assets")

        print_records(assets)

        # ----------------------------------------------------
        # 7. Extracted tables
        # ----------------------------------------------------

        print_section("7. EXTRACTED TABLE INVENTORY")

        extracted_tables = fetch_target_records(
            db,
            "extracted_tables",
        )

        print_records(extracted_tables)

        # ----------------------------------------------------
        # 8. Physical file inventory
        # ----------------------------------------------------

        print_section("8. PHYSICAL FILE INVENTORY")

        file_records = []

        for document in documents:
            file_records.append({
                "id": document.get("id"),
                "file_path": document.get("file_path"),
                "file_name": document.get("file_name"),
                "asset_type": "original_pdf",
            })

        file_records.extend(assets)

        print_file_inventory(file_records)

        # ----------------------------------------------------
        # 9. Qdrant point counts
        # ----------------------------------------------------

        print_section("9. QDRANT VECTOR INVENTORY")

        qdrant_service = get_qdrant_service()

        collection_name = qdrant_service.collection_name

        collection_count = qdrant_service.get_collection_count()

        print(f"Collection: {collection_name}")
        print(f"Total collection points: {collection_count}")

        target_qdrant_total = 0

        for document_name, details in TARGET_DOCUMENTS.items():
            document_id = details["document_id"]

            result = qdrant_service.client.count(
                collection_name=collection_name,
                count_filter=Filter(
                    must=[
                        FieldCondition(
                            key="document_id",
                            match=MatchValue(value=document_id),
                        )
                    ]
                ),
                exact=True,
            )

            count = result.count
            target_qdrant_total += count

            print(f"{document_name}: {count} points")

        print("-" * 40)
        print(
            "Total target document points: "
            f"{target_qdrant_total}"
        )

        # ----------------------------------------------------
        # 10. Final summary
        # ----------------------------------------------------

        print_section("10. RESET SCOPE SUMMARY")

        print(f"Target documents: {len(documents)}")
        print(f"Target versions: {len(versions)}")
        print(f"Document assets: {len(assets)}")
        print(f"Extracted tables: {len(extracted_tables)}")
        print(
            f"Related PostgreSQL records: "
            f"{total_related_records}"
        )
        print(f"Target Qdrant points: {target_qdrant_total}")

        print("\nInspection completed successfully.")
        print("No records or files were modified or deleted.")

    except Exception as exc:
        print_section("INSPECTION FAILED")
        print(f"{type(exc).__name__}: {exc}")
        raise

    finally:
        db.close()

        if qdrant_service is not None:
            qdrant_service.close()

        print("\nDatabase and Qdrant connections closed.")


if __name__ == "__main__":
    output_dir = BACKEND_DIR / "test_reports"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    report_path = (
        output_dir / f"reset_scope_inspection_{timestamp}.txt"
    )

    original_stdout = sys.stdout

    try:
        with open(
            report_path,
            "w",
            encoding="utf-8",
        ) as report_file:
            sys.stdout = report_file
            main()

    except Exception:
        raise

    finally:
        sys.stdout = original_stdout

    print("\nInspection report generated.")
    print(f"Report location: {report_path}")
