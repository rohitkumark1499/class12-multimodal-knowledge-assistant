from datetime import datetime
from pathlib import Path
import shutil

from sqlalchemy import text, bindparam
from qdrant_client.models import Filter, FieldCondition, MatchValue, FilterSelector

from app.db.database import SessionLocal
from app.services.qdrant_service import get_qdrant_service


BACKEND_DIR = Path(__file__).resolve().parents[1]
STORAGE_DIR = BACKEND_DIR / "storage"
DOCUMENT_STORAGE_DIR = STORAGE_DIR / "documents"
ASSET_STORAGE_DIR = STORAGE_DIR / "extracted_assets"
QUARANTINE_BASE = STORAGE_DIR / ".reset_quarantine"

SCHEMA = "cka"

TARGETS = {
    "Animal Kingdom.pdf": {
        "id": "ae89359c-94f8-475b-9cbe-28e9f4f7b7a9",
        "version_id": "3fa01496-6871-4603-b3b2-131dd7a98ca2",
        "points": 24,
    },
    "Coordination Compounds.pdf": {
        "id": "d393e841-23e7-4cf4-9dfd-05657fd32b22",
        "version_id": "c54c7868-9a3e-4e17-8fb0-646e8ee9f446",
        "points": 45,
    },
}

DOCUMENT_IDS = [item["id"] for item in TARGETS.values()]


def resolve_and_validate(path_value, allowed_directory):
    path = Path(path_value)

    if not path.is_absolute():
        path = BACKEND_DIR / path

    path = path.resolve()
    allowed = allowed_directory.resolve()

    try:
        path.relative_to(allowed)
    except ValueError as exc:
        raise RuntimeError(
            f"Unsafe file path outside permitted directory: {path}"
        ) from exc

    return path


def get_file_paths(db):
    paths = []

    # Original uploaded PDFs.
    rows = db.execute(
        text("""
            SELECT file_path
            FROM cka.documents
            WHERE id IN :ids
        """).bindparams(bindparam("ids", expanding=True)),
        {"ids": DOCUMENT_IDS},
    ).all()

    for row in rows:
        if row.file_path:
            paths.append(
                resolve_and_validate(
                    row.file_path,
                    DOCUMENT_STORAGE_DIR,
                )
            )

    # Version-level files, if present.
    version_columns = {
        row[0]
        for row in db.execute(text("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'cka'
              AND table_name = 'document_versions'
        """)).all()
    }

    if "file_path" in version_columns:
        rows = db.execute(
            text("""
                SELECT file_path
                FROM cka.document_versions
                WHERE document_id IN :ids
            """).bindparams(bindparam("ids", expanding=True)),
            {"ids": DOCUMENT_IDS},
        ).all()

        for row in rows:
            if row.file_path:
                paths.append(
                    resolve_and_validate(
                        row.file_path,
                        DOCUMENT_STORAGE_DIR,
                    )
                )

    # Extracted assets.
    rows = db.execute(
        text("""
            SELECT file_path
            FROM cka.document_assets
            WHERE document_id IN :ids
        """).bindparams(bindparam("ids", expanding=True)),
        {"ids": DOCUMENT_IDS},
    ).all()

    for row in rows:
        if row.file_path:
            paths.append(
                resolve_and_validate(
                    row.file_path,
                    ASSET_STORAGE_DIR,
                )
            )

    # Deduplicate paths.
    return list(dict.fromkeys(paths))


def verify_backup():
    backups = sorted(
        (BACKEND_DIR / "backups").glob(
            "before_document_reset_*.dump"
        ),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    if not backups:
        raise RuntimeError("Database backup not found.")

    backup = backups[0]

    if backup.stat().st_size == 0:
        raise RuntimeError("Database backup is empty.")

    print(f"Backup verified: {backup}")
    print(f"Backup size: {backup.stat().st_size:,} bytes")


def verify_documents(db):
    rows = db.execute(
        text("""
            SELECT id, file_name
            FROM cka.documents
            WHERE id IN :ids
            ORDER BY file_name
        """).bindparams(bindparam("ids", expanding=True)),
        {"ids": DOCUMENT_IDS},
    ).all()

    if len(rows) != 2:
        raise RuntimeError(
            f"Expected exactly 2 target documents; found {len(rows)}."
        )

    found_ids = {str(row.id) for row in rows}

    if found_ids != set(DOCUMENT_IDS):
        raise RuntimeError("Target document IDs do not match.")

    for row in rows:
        print(f"Verified document: {row.file_name} ({row.id})")


def verify_qdrant(qdrant):
    collection = qdrant.collection_name
    total = qdrant.get_collection_count()

    if total != 69:
        raise RuntimeError(
            f"Expected 69 total Qdrant points; found {total}."
        )

    for name, details in TARGETS.items():
        result = qdrant.client.count(
            collection_name=collection,
            count_filter=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=details["id"]),
                    )
                ]
            ),
            exact=True,
        )

        if result.count != details["points"]:
            raise RuntimeError(
                f"Unexpected point count for {name}: {result.count}"
            )

        print(f"Verified Qdrant points: {name}: {result.count}")


def main():
    db = SessionLocal()
    qdrant = None
    quarantine = None
    database_committed = False
    moved_files = []

    try:
        print("\nPRE-RESET SAFETY CHECKS")
        print("=" * 60)

        verify_backup()
        verify_documents(db)

        qdrant = get_qdrant_service()
        verify_qdrant(qdrant)

        files = get_file_paths(db)

        if len(files) != 97:
            raise RuntimeError(
                f"Expected 97 unique file paths; found {len(files)}."
            )

        missing = [path for path in files if not path.is_file()]

        if missing:
            raise RuntimeError(
                "Some target files are missing:\n"
                + "\n".join(str(path) for path in missing)
            )

        print(f"\nVerified physical files: {len(files)}")
        print("All target files exist.")
        print("No duplicate paths after deduplication.")

        print("\nRESET SCOPE")
        print("=" * 60)
        print("Documents: 2")
        print("Versions: 2")
        print("Assets: 95")
        print("Chunks: 69")
        print("Extracted tables: 6")
        print("Ingestion jobs: 2")
        print("Total PostgreSQL records including documents: 176")
        print("Qdrant points: 69")
        print("Physical files: 97")
        print("\nPreserved: users, roles, subjects, conversations, messages.")
        print("Preserved: Qdrant collection and database schema.")

        confirmation = input(
            "\nType RESET TWO DOCUMENTS to continue: "
        ).strip()

        if confirmation != "RESET TWO DOCUMENTS":
            print("Reset cancelled. No data was changed.")
            return

        # Move only the verified files into a dedicated quarantine.
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        quarantine = QUARANTINE_BASE / timestamp
        quarantine.mkdir(parents=True, exist_ok=False)

        print("\nMoving target files into quarantine...")

        for original in files:
            relative = original.relative_to(BACKEND_DIR)
            destination = quarantine / relative
            destination.parent.mkdir(parents=True, exist_ok=True)

            shutil.move(str(original), str(destination))
            moved_files.append((original, destination))

        print(f"Quarantined files: {len(moved_files)}")

        # Delete the two parent documents.
        # The verified database foreign keys cascade to dependent rows.
        try:
           result = db.execute(
                text("""
                    DELETE FROM cka.documents
                    WHERE id IN :ids
                """).bindparams(bindparam("ids", expanding=True)),
                {"ids": DOCUMENT_IDS},
            )
           
           if result.rowcount != 2:
                db.rollback()
                raise RuntimeError(
                    f"Expected to delete 2 documents; "
                    f"deleted {result.rowcount}."
                )
           db.commit()
           database_committed = True

        except Exception:
            # Restore files if the database transaction failed.
            for original, quarantined in reversed(moved_files):
                if quarantined.exists():
                    original.parent.mkdir(
                        parents=True,
                        exist_ok=True,
                    )
                    shutil.move(str(quarantined), str(original))

            raise

        print("PostgreSQL document deletion committed.")

        # Delete only points belonging to the two target documents.
        combined_filter = Filter(
            should=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=document_id),
                )
                for document_id in DOCUMENT_IDS
            ]
        )

        qdrant.client.delete(
            collection_name=qdrant.collection_name,
            points_selector=FilterSelector(filter=combined_filter),
            wait=True,
        )

        remaining = qdrant.get_collection_count()

        if remaining != 0:
            raise RuntimeError(
                f"Expected 0 remaining points; found {remaining}. "
                f"Quarantined files retained at: {quarantine}"
            )

        print("Qdrant target points deleted.")
        print("Qdrant collection preserved.")
        print(f"Remaining collection points: {remaining}")

        # Permanently remove only this reset's quarantine directory.
        shutil.rmtree(quarantine)

        print("\nRESET COMPLETED SUCCESSFULLY")
        print("=" * 60)
        print("Target PostgreSQL records deleted.")
        print("Target Qdrant points deleted.")
        print("97 target physical files deleted.")
        print("Unrelated records and files preserved.")
        print(f"Database backup retained.")

    except Exception as exc:
            print("\nRESET FAILED")
            print(f"{type(exc).__name__}: {exc}")

            # Restore files if PostgreSQL deletion was not committed.
            if not database_committed:
                for original, quarantined in reversed(moved_files):
                    if quarantined.exists():
                        original.parent.mkdir(
                            parents=True,
                            exist_ok=True,
                        )
                        shutil.move(str(quarantined), str(original))

            if quarantine and quarantine.exists():
                print(f"Quarantine retained at: {quarantine}")

            if database_committed:
                print(
                    "WARNING: PostgreSQL deletion was committed. "
                    "Do not restore files or rerun blindly. "
                    "Inspect Qdrant and the quarantine first."
                )

            raise

    finally:
        db.close()

        if qdrant is not None:
            qdrant.close()


if __name__ == "__main__":
    main()