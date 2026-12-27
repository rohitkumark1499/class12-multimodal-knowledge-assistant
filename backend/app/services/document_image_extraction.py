
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pymupdf


MIN_IMAGE_WIDTH = 80
MIN_IMAGE_HEIGHT = 80

# Images covering most of a page are likely page backgrounds.
MAX_PAGE_AREA_RATIO = 0.70

JPEG2000_EXTENSIONS = {"jpx", "jp2", "j2k"}


def _extract_image_bytes(
    pdf: pymupdf.Document,
    xref: int,
    smask_xref: int,
) -> tuple[bytes, str, int, int]:
    """Extract an image, reconstructing its soft mask when present."""

    if smask_xref:
        base_pixmap = pymupdf.Pixmap(pdf, xref)
        mask_pixmap = pymupdf.Pixmap(pdf, smask_xref)

        reconstructed = pymupdf.Pixmap(
            base_pixmap,
            mask_pixmap,
        )

        return (
            reconstructed.tobytes("png"),
            "png",
            reconstructed.width,
            reconstructed.height,
        )

    extracted = pdf.extract_image(xref)

    return (
        extracted["image"],
        extracted["ext"].lower(),
        extracted["width"],
        extracted["height"],
    )


def _normalize_image(
    pdf: pymupdf.Document,
    xref: int,
    image_bytes: bytes,
    extension: str,
    width: int,
    height: int,
) -> tuple[bytes, str, int, int]:
    """Convert JPEG 2000 images into browser-compatible RGB PNG files."""

    extension = extension.lower().lstrip(".")

    if extension not in JPEG2000_EXTENSIONS:
        return image_bytes, extension, width, height

    try:
        pixmap = pymupdf.Pixmap(pdf, xref)

        # Convert CMYK or other unsupported colorspaces to RGB.
        rgb_pixmap = pymupdf.Pixmap(
            pymupdf.csRGB,
            pixmap,
        )

        png_bytes = rgb_pixmap.tobytes("png")

        return (
            png_bytes,
            "png",
            rgb_pixmap.width,
            rgb_pixmap.height,
        )

    except Exception as exc:
        raise ValueError(
            f"Unable to convert JPEG 2000 image to RGB PNG "
            f"(original format: {extension}, xref: {xref})."
        ) from exc


    
def extract_document_images(
    file_path: str | Path,
    output_dir: str | Path,
    *,
    min_width: int = MIN_IMAGE_WIDTH,
    min_height: int = MIN_IMAGE_HEIGHT,
    max_page_area_ratio: float = MAX_PAGE_AREA_RATIO,
) -> dict[str, Any]:
    """Extract embedded images from a PDF for the POC.

    Reconstructs images containing soft masks.

    Converts JPEG 2000 images to PNG for browser compatibility.

    Skips small images, likely page backgrounds, duplicate image content,
    and duplicate references on the same page.

    OCR, captions, diagram classification, and image descriptions
    are intentionally omitted.
    """

    pdf_path = Path(file_path)
    destination = Path(output_dir)

    if not pdf_path.exists():
        raise FileNotFoundError(
            f"PDF file not found: {pdf_path}"
        )

    if not pdf_path.is_file():
        raise ValueError(
            "The supplied path is not a file."
        )

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(
            "Only PDF files are supported."
        )

    if min_width <= 0 or min_height <= 0:
        raise ValueError(
            "Minimum image dimensions must be positive."
        )

    if not 0 < max_page_area_ratio <= 1:
        raise ValueError(
            "max_page_area_ratio must be between 0 and 1."
        )

    destination.mkdir(
        parents=True,
        exist_ok=True,
    )

    assets: list[dict[str, Any]] = []

    skipped = {
        "soft_masks_reconstructed": 0,
        "mask_reconstruction_errors": 0,
        "small_images": 0,
        "duplicate_references": 0,
        "duplicate_images": 0,
        "page_backgrounds": 0,
        "missing_placements": 0,
    }

    seen_content_hashes: set[str] = set()

    with pymupdf.open(pdf_path) as pdf:

        if pdf.is_encrypted:
            raise ValueError(
                "Encrypted PDF files are not supported."
            )

        page_count = pdf.page_count

        if page_count == 0:
            raise ValueError(
                "The PDF contains no pages."
            )

        for page_index in range(page_count):

            page = pdf.load_page(page_index)
            page_number = page_index + 1

            page_area = abs(
                page.rect.width * page.rect.height
            )

            seen_xrefs: set[int] = set()

            for image_info in page.get_images(full=True):

                xref = image_info[0]
                smask_xref = image_info[1]

                if xref in seen_xrefs:
                    skipped["duplicate_references"] += 1
                    continue

                seen_xrefs.add(xref)

                if smask_xref:
                    try:
                        (
                            image_bytes,
                            extension,
                            width,
                            height,
                        ) = _extract_image_bytes(
                            pdf,
                            xref,
                            smask_xref,
                        )

                        skipped["soft_masks_reconstructed"] += 1

                    except Exception:
                        skipped["mask_reconstruction_errors"] += 1
                        continue

                else:
                    (
                        image_bytes,
                        extension,
                        width,
                        height,
                    ) = _extract_image_bytes(
                        pdf,
                        xref,
                        0,
                    )

                if width < min_width or height < min_height:
                    skipped["small_images"] += 1
                    continue

                placements = page.get_image_rects(xref)

                if not placements:
                    skipped["missing_placements"] += 1
                    continue

                # First placement is sufficient for this POC.
                rect = placements[0]

                placement_area = abs(
                    rect.width * rect.height
                )

                area_ratio = (
                    placement_area / page_area
                    if page_area > 0
                    else 0
                )

                if area_ratio >= max_page_area_ratio:
                    skipped["page_backgrounds"] += 1
                    continue

                (
                    image_bytes,
                    extension,
                    width,
                    height,
                ) = _normalize_image(
                    pdf,
                    xref,
                    image_bytes,
                    extension,
                    width,
                    height,
                )

                content_hash = hashlib.sha256(
                    image_bytes
                ).hexdigest()

                if content_hash in seen_content_hashes:
                    skipped["duplicate_images"] += 1
                    continue

                seen_content_hashes.add(content_hash)

                image_index = len(assets) + 1

                filename = (
                    f"page_{page_number:03d}_"
                    f"image_{image_index:03d}.{extension}"
                )

                saved_path = destination / filename

                saved_path.write_bytes(image_bytes)

                assets.append(
                    {
                        "page_number": page_number,
                        "image_index": image_index,
                        "asset_type": "image",
                        "file_path": str(saved_path),
                        "image_format": extension,
                        "width": width,
                        "height": height,
                        "bounding_box": {
                            "x0": round(rect.x0, 2),
                            "y0": round(rect.y0, 2),
                            "x1": round(rect.x1, 2),
                            "y1": round(rect.y1, 2),
                        },
                        "source_metadata": {
                            "pdf_image_xref": xref,
                            "soft_mask_xref": (
                                smask_xref or None
                            ),
                            "sha256": content_hash,
                        },
                    }
                )

    return {
        "metadata": {
            "file_name": pdf_path.name,
            "page_count": page_count,
            "image_count": len(assets),
        },
        "assets": assets,
        "skipped": skipped,
    }
