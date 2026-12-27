
from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.crud.document_asset import (
    create_document_asset,
    get_assets_by_version,
)
from app.services.document_image_extraction import (
    extract_document_images,
)


BACKEND_DIR = Path(__file__).resolve().parents[2]

ASSET_STORAGE_DIR = (
    BACKEND_DIR / "storage" / "extracted_assets"
)


def persist_document_images(
    db: Session,
    document_id: UUID,
    version_id: UUID,
    pdf_path: str | Path,
) -> dict[str, Any]:
    """Extract PDF images and persist their metadata in document_assets.

    Images are stored in a version-specific directory.
    Existing asset records for the same version are not duplicated.

    This service does not create or modify document/version records.
    """

    document_id = UUID(str(document_id))
    version_id = UUID(str(version_id))

    source_pdf = Path(pdf_path)

    if not source_pdf.exists():
        raise FileNotFoundError(
            f"PDF file not found: {source_pdf}"
        )

    if not source_pdf.is_file():
        raise ValueError(
            "The supplied PDF path is not a file."
        )

    if source_pdf.suffix.lower() != ".pdf":
        raise ValueError(
            "Only PDF files are supported."
        )

    # Permanent, version-specific asset directory.
    relative_asset_dir = (
        Path("storage")
        / "extracted_assets"
        / str(document_id)
        / str(version_id)
    )

    absolute_asset_dir = BACKEND_DIR / relative_asset_dir

    absolute_asset_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Extract images directly into their permanent location.
    extraction_result = extract_document_images(
        file_path=source_pdf,
        output_dir=absolute_asset_dir,
    )

    # Load existing asset records for idempotency.
    existing_assets = get_assets_by_version(
        db,
        version_id,
    )

    existing_paths = {
        Path(asset.file_path).as_posix().lstrip("./")
        for asset in existing_assets
    }

    existing_names = {
        asset.file_name
        for asset in existing_assets
        if asset.file_name
    }

    persisted_assets = []
    skipped_existing = 0

    for image_data in extraction_result["assets"]:

        extracted_path = Path(image_data["file_path"])

        # Store a backend-relative path in PostgreSQL.
        try:
            relative_file_path = (
                extracted_path
                .resolve()
                .relative_to(BACKEND_DIR.resolve())
                .as_posix()
            )
        except ValueError as exc:
            raise ValueError(
                "Extracted image path is outside the backend directory."
            ) from exc

        file_name = extracted_path.name

        # Avoid duplicate database records on reruns.
        if (
            relative_file_path in existing_paths
            or file_name in existing_names
        ):
            skipped_existing += 1
            continue

        if not extracted_path.exists() or extracted_path.stat().st_size == 0:
            raise ValueError(
                f"Extracted image is missing or empty: {extracted_path}"
            )

        asset_data = {
            "document_id": document_id,
            "version_id": version_id,
            "asset_type": "image",
            "file_path": relative_file_path,
            "file_name": file_name,
            "page_number": image_data["page_number"],
            "caption": None,
            "description": None,
            "source_order": image_data["image_index"],
        }

        asset = create_document_asset(
            db,
            asset_data,
        )

        persisted_assets.append(asset)

        # Update in-memory sets for this execution.
        existing_paths.add(relative_file_path)
        existing_names.add(file_name)

    return {
        "document_id": str(document_id),
        "version_id": str(version_id),
        "extraction": extraction_result["metadata"],
        "skipped": extraction_result["skipped"],
        "persisted_count": len(persisted_assets),
        "skipped_existing_count": skipped_existing,
        "assets": [
            {
                "id": str(asset.id),
                "file_name": asset.file_name,
                "file_path": asset.file_path,
                "page_number": asset.page_number,
                "source_order": asset.source_order,
                "asset_type": asset.asset_type,
            }
            for asset in persisted_assets
        ],
    }
