from pathlib import Path

from app.services.document_image_extraction import extract_document_images

BACKEND_DIR = Path(__file__).resolve().parents[1]

PDF_PATH = Path(
    "storage/documents/"
    "c1bd6f3d8120499181ef6d57e238b8f3.pdf"
)

OUTPUT_DIR = BACKEND_DIR / "storage" / "extracted_assets" / "animal_kingdom_poc"


def main() -> None:
    result = extract_document_images(PDF_PATH, OUTPUT_DIR)
    assets = result["assets"]

    assert result["metadata"]["page_count"] == 18
    assert result["metadata"]["image_count"] == len(assets)
    assert assets, "No standalone embedded images were extracted."

    for asset in assets:
        path = Path(asset["file_path"])
        assert path.exists(), f"Missing extracted file: {path}"
        assert path.stat().st_size > 0, f"Empty extracted file: {path}"
        assert asset["page_number"] >= 1
        assert asset["width"] >= 80
        assert asset["height"] >= 80
        assert set(asset["bounding_box"]) == {"x0", "y0", "x1", "y1"}

    print("PDF IMAGE EXTRACTION POC")
    print("========================")
    print(f"PDF: {result['metadata']['file_name']}")
    print(f"Pages: {result['metadata']['page_count']}")
    print(f"Extracted images: {result['metadata']['image_count']}")
    print(f"Files exist and are non-empty: {len(assets)}/{len(assets)}")
    print(f"Skipped: {result['skipped']}")
    print("All basic image extraction checks passed.")

    print("\nExtracted assets by page:")
    for asset in assets:
        print(
            f"Page {asset['page_number']:>2} | "
            f"{asset['width']}x{asset['height']} | "
            f"{asset['image_format']} | {Path(asset['file_path']).name}"
        )


if __name__ == "__main__":
    main()
