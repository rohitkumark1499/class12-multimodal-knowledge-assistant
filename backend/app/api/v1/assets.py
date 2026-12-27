
import mimetypes
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_student
from app.db.database import get_db
from app.models.document import Document
from app.models.document_asset import DocumentAsset
from app.models.subject import Subject
from app.models.user import User


BACKEND_DIR = Path(__file__).resolve().parents[3]

ASSET_STORAGE_DIR = (
    BACKEND_DIR / "storage" / "extracted_assets"
).resolve()

router = APIRouter(
    prefix="/assets",
    tags=["Document Assets"],
)


@router.get("/{asset_id}")
def get_document_asset(
    asset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    asset = (
        db.query(DocumentAsset)
        .join(
            Document,
            DocumentAsset.document_id == Document.id,
        )
        .join(
            Subject,
            Document.subject_id == Subject.id,
        )
        .filter(
            DocumentAsset.id == asset_id,
            Document.status == "completed",
            Document.is_active.is_(True),
            Subject.is_active.is_(True),
        )
        .first()
    )

    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found.",
        )

    try:
        stored_path = Path(asset.file_path)

        if stored_path.is_absolute():
            raise ValueError("Absolute asset paths are not allowed.")

        resolved_path = (
            BACKEND_DIR / stored_path
        ).resolve(strict=True)

        # Ensure the resolved file remains inside the asset directory.
        resolved_path.relative_to(ASSET_STORAGE_DIR)

    except (ValueError, OSError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset file not found.",
        )

    if not resolved_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset file not found.",
        )

    media_type, _ = mimetypes.guess_type(str(resolved_path))

    if resolved_path.suffix.lower() in {".jpx", ".jp2", ".j2k"}:
        media_type = "image/jp2"

    if not media_type or not media_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported asset file type."
        )

    return FileResponse(
        path=resolved_path,
        media_type=media_type,
        filename=resolved_path.name,
        content_disposition_type="inline",
    )
