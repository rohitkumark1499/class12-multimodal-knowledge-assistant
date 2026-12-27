
from pathlib import Path
from uuid import UUID

from app.crud.document_asset import get_assets_by_version
from app.db.database import SessionLocal
from app.services.document_image_persistence import (
    persist_document_images,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

DOCUMENT_ID = UUID(
    "cc358b07-9024-41c4-97d0-32cf53c09d98"
)

VERSION_ID = UUID(
    "783640b4-b615-41f2-a5f3-7dc987a4eb02"
)

PDF_PATH = (
    BACKEND_DIR
    / "storage"
    / "documents"
    / "c1bd6f3d8120499181ef6d57e238b8f3.pdf"
)


def test_document_image_persistence():

    if not PDF_PATH.exists():
        raise FileNotFoundError(
            f"Source PDF not found: {PDF_PATH}"
        )

    db = SessionLocal()

    try:
        print("\nIMAGE PERSISTENCE TEST")
        print("======================")

        # First execution.
        print("\nFIRST EXECUTION")
        first_result = persist_document_images(
            db=db,
            document_id=DOCUMENT_ID,
            version_id=VERSION_ID,
            pdf_path=PDF_PATH,
        )

        print(
            "Extracted images:",
            first_result["extraction"]["image_count"],
        )

        print(
            "New database records:",
            first_result["persisted_count"],
        )

        print(
            "Already existing records skipped:",
            first_result["skipped_existing_count"],
        )

        # Second execution to verify idempotency.
        print("\nSECOND EXECUTION")
        second_result = persist_document_images(
            db=db,
            document_id=DOCUMENT_ID,
            version_id=VERSION_ID,
            pdf_path=PDF_PATH,
        )

        print(
            "New database records:",
            second_result["persisted_count"],
        )

        print(
            "Already existing records skipped:",
            second_result["skipped_existing_count"],
        )

        # Verify database records.
        assets = get_assets_by_version(
            db,
            VERSION_ID,
        )

        image_assets = [
            asset
            for asset in assets
            if asset.asset_type == "image"
        ]

        print("\nDATABASE VALIDATION")
        print("===================")

        print(
            "Total image records:",
            len(image_assets),
        )

        all_files_exist = True
        non_empty_files = True
        correct_document_ids = True
        correct_version_ids = True

        for asset in image_assets:

            absolute_path = (
                BACKEND_DIR / asset.file_path
            )

            if not absolute_path.exists():
                all_files_exist = False

            elif absolute_path.stat().st_size == 0:
                non_empty_files = False

            if asset.document_id != DOCUMENT_ID:
                correct_document_ids = False

            if asset.version_id != VERSION_ID:
                correct_version_ids = False

        print(
            "All asset files exist:",
            all_files_exist,
        )

        print(
            "All files are non-empty:",
            non_empty_files,
        )

        print(
            "Document IDs correct:",
            correct_document_ids,
        )

        print(
            "Version IDs correct:",
            correct_version_ids,
        )

        print("\nIDEMPOTENCY VALIDATION")
        print("======================")

        second_run_created_no_records = (
            second_result["persisted_count"] == 0
        )

        print(
            "Second run created no duplicates:",
            second_run_created_no_records,
        )

        # Final assertions.
        assert all_files_exist
        assert non_empty_files
        assert correct_document_ids
        assert correct_version_ids
        assert second_run_created_no_records

        print("\nALL IMAGE PERSISTENCE CHECKS PASSED")

    finally:
        db.close()


if __name__ == "__main__":
    test_document_image_persistence()
