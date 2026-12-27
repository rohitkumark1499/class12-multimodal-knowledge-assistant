from pathlib import Path
from sqlalchemy import text

from app.db.database import SessionLocal
from app.services.qdrant_service import get_qdrant_service


DOCUMENT_IDS = [
    "ae89359c-94f8-475b-9cbe-28e9f4f7b7a9",
    "d393e841-23e7-4cf4-9dfd-05657fd32b22",
]

BACKEND_DIR = Path(__file__).resolve().parents[1]
STORAGE_DIR = BACKEND_DIR / "storage"


def main():
    db = SessionLocal()
    qdrant = None

    try:
        print("\nPOST-RESET DATABASE VERIFICATION")
        print("=" * 55)

        checks = {
            "documents": ("documents", "id"),
            "versions": ("document_versions", "document_id"),
            "chunks": ("document_chunks", "document_id"),
            "assets": ("document_assets", "document_id"),
            "extracted_tables": ("extracted_tables", "document_id"),
            "ingestion_jobs": ("ingestion_jobs", "document_id"),
        }

        for label, (table, column) in checks.items():
            count = db.execute(
                text(f"""
                    SELECT COUNT(*)
                    FROM cka.{table}
                    WHERE {column} IN :ids
                """).bindparams(
                    __import__("sqlalchemy").bindparam(
                        "ids", expanding=True
                    )
                ),
                {"ids": DOCUMENT_IDS},
            ).scalar_one()

            print(f"{label}: {count}")

            assert count == 0, (
                f"Expected zero {label}; found {count}"
            )

        print("\nQDRANT VERIFICATION")
        print("=" * 55)

        qdrant = get_qdrant_service()
        qdrant_count = qdrant.get_collection_count()

        print(f"Collection: {qdrant.collection_name}")
        print(f"Remaining points: {qdrant_count}")

        assert qdrant_count == 0

        print("\nSTORAGE VERIFICATION")
        print("=" * 55)

        quarantine = STORAGE_DIR / ".reset_quarantine"

        print(
            "Remaining quarantine directories:",
            list(quarantine.iterdir()) if quarantine.exists() else []
        )

        print("\nRESET VERIFICATION PASSED")

    finally:
        db.close()

        if qdrant is not None:
            qdrant.close()


if __name__ == "__main__":
    main()