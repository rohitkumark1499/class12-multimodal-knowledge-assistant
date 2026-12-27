
import uuid
from collections import defaultdict
from pathlib import PurePath
from typing import Any

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models.document_asset import DocumentAsset


def retrieve_assets_for_citations(
    db: Session,
    citations: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Retrieve document assets associated with cited pages.

    Matching criteria:
    - document_id
    - version_id
    - page_number

    Features:
    - Deduplicates assets by asset ID.
    - Associates assets with matching citations.
    - Prefers PNG over JPX when both represent the same image.
    - Retains JPX when no PNG counterpart exists.
    """

    if not citations:
        return []

    page_references = defaultdict(list)

    for citation in citations:
        try:
            document_id = uuid.UUID(str(citation["document_id"]))
            version_id = uuid.UUID(str(citation["version_id"]))
        except (KeyError, ValueError, TypeError, AttributeError):
            continue

        page_number = citation.get("page_number")

        if (
            isinstance(page_number, bool)
            or not isinstance(page_number, int)
            or page_number <= 0
        ):
            continue

        reference_key = (
            document_id,
            version_id,
            page_number,
        )

        citation_reference = {
            "source_id": citation.get("source_id"),
            "chunk_id": citation.get("chunk_id"),
            "page_number": page_number,
            "chapter_title": citation.get("chapter_title"),
            "section_title": citation.get("section_title"),
        }

        if citation_reference not in page_references[reference_key]:
            page_references[reference_key].append(
                citation_reference
            )

    if not page_references:
        return []

    conditions = [
        and_(
            DocumentAsset.document_id == document_id,
            DocumentAsset.version_id == version_id,
            DocumentAsset.page_number == page_number,
        )
        for document_id, version_id, page_number
        in page_references
    ]

    assets = (
        db.query(DocumentAsset)
        .filter(or_(*conditions))
        .order_by(
            DocumentAsset.document_id.asc(),
            DocumentAsset.page_number.asc(),
            DocumentAsset.source_order.asc(),
            DocumentAsset.id.asc(),
        )
        .all()
    )

    # Identify PNG assets by document, version, page and filename stem.
    png_stems = set()

    for asset in assets:
        suffix = PurePath(asset.file_name).suffix.lower()

        if suffix == ".png":
            png_stems.add(
                (
                    asset.document_id,
                    asset.version_id,
                    asset.page_number,
                    PurePath(asset.file_name).stem.lower(),
                )
            )

    results = []

    for asset in assets:
        suffix = PurePath(asset.file_name).suffix.lower()

        asset_stem_key = (
            asset.document_id,
            asset.version_id,
            asset.page_number,
            PurePath(asset.file_name).stem.lower(),
        )

        # Skip JPX/JP2 when a corresponding PNG exists.
        if suffix in {".jpx", ".jp2"} and asset_stem_key in png_stems:
            continue

        reference_key = (
            asset.document_id,
            asset.version_id,
            asset.page_number,
        )

        matched_citations = page_references.get(
            reference_key,
            [],
        )

        results.append(
            {
                "asset_id": str(asset.id),
                "document_id": str(asset.document_id),
                "version_id": str(asset.version_id),
                "asset_type": asset.asset_type,
                "file_name": asset.file_name,
                "page_number": asset.page_number,
                "caption": asset.caption,
                "description": asset.description,
                "source_order": asset.source_order,
                "image_url": f"/api/v1/assets/{asset.id}",
                "matched_citations": matched_citations,
            }
        )

    return results
