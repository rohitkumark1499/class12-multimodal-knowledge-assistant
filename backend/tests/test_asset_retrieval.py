
import uuid

from app.db.database import SessionLocal
from app.models.document_asset import DocumentAsset
from app.services.asset_retrieval import retrieve_assets_for_citations


def main():
    print("=" * 70)
    print("ASSET RETRIEVAL SERVICE TEST")
    print("=" * 70)

    db = SessionLocal()

    try:
        # --------------------------------------------------
        # TEST 1: Retrieve an existing asset
        # --------------------------------------------------

        print("\nTEST 1: Retrieve assets for a valid citation")
        print("-" * 70)

        existing_asset = (
            db.query(DocumentAsset)
            .filter(
                DocumentAsset.page_number.isnot(None)
            )
            .order_by(
                DocumentAsset.document_id,
                DocumentAsset.page_number,
                DocumentAsset.source_order,
            )
            .first()
        )

        assert existing_asset is not None, (
            "No existing document assets found in database."
        )

        citation = {
            "source_id": "S1",
            "chunk_id": str(uuid.uuid4()),
            "document_id": str(existing_asset.document_id),
            "version_id": str(existing_asset.version_id),
            "page_number": existing_asset.page_number,
            "chapter_title": "Test Chapter",
            "section_title": "Test Section",
        }

        results = retrieve_assets_for_citations(
            db=db,
            citations=[citation],
        )

        print(f"Document ID: {existing_asset.document_id}")
        print(f"Version ID: {existing_asset.version_id}")
        print(f"Page Number: {existing_asset.page_number}")
        print(f"Retrieved Assets: {len(results)}")

        assert len(results) > 0, (
            "No assets retrieved for a valid citation."
        )

        for index, asset in enumerate(results, start=1):
            print(f"\nAsset {index}")
            print(f"Asset ID: {asset['asset_id']}")
            print(f"File: {asset['file_name']}")
            print(f"Type: {asset['asset_type']}")
            print(f"Page: {asset['page_number']}")
            print(f"Image URL: {asset['image_url']}")
            print(
                f"Matched Citations: "
                f"{len(asset['matched_citations'])}"
            )

            assert asset["document_id"] == str(
                existing_asset.document_id
            )

            assert asset["version_id"] == str(
                existing_asset.version_id
            )

            assert asset["page_number"] == (
                existing_asset.page_number
            )

            assert asset["image_url"].startswith(
                "/api/v1/assets/"
            )

            assert len(asset["matched_citations"]) == 1

            assert (
                asset["matched_citations"][0]["source_id"]
                == "S1"
            )

        print("\nTEST 1 PASSED")

        # --------------------------------------------------
        # TEST 2: Multiple citations for the same page
        # --------------------------------------------------

        print(
            "\nTEST 2: Multiple citations referencing the same page"
        )
        print("-" * 70)

        citation_1 = {
            **citation,
            "source_id": "S1",
            "chunk_id": str(uuid.uuid4()),
        }

        citation_2 = {
            **citation,
            "source_id": "S2",
            "chunk_id": str(uuid.uuid4()),
        }

        results = retrieve_assets_for_citations(
            db=db,
            citations=[citation_1, citation_2],
        )

        print(f"Retrieved Assets: {len(results)}")

        assert len(results) > 0

        asset_ids = [
            asset["asset_id"]
            for asset in results
        ]

        assert len(asset_ids) == len(set(asset_ids)), (
            "Duplicate assets were returned."
        )

        for asset in results:
            matched_source_ids = {
                item["source_id"]
                for item in asset["matched_citations"]
            }

            assert matched_source_ids == {"S1", "S2"}, (
                "Asset is missing one or more citation references."
            )

        print(
            "All assets are unique and associated with both citations."
        )
        print("TEST 2 PASSED")

        # --------------------------------------------------
        # TEST 3: Empty citations
        # --------------------------------------------------

        print("\nTEST 3: Empty citation list")
        print("-" * 70)

        results = retrieve_assets_for_citations(
            db=db,
            citations=[],
        )

        assert results == []

        print("Returned empty list correctly.")
        print("TEST 3 PASSED")

        # --------------------------------------------------
        # TEST 4: Invalid document and version IDs
        # --------------------------------------------------

        print("\nTEST 4: Invalid document/version IDs")
        print("-" * 70)

        invalid_citation = {
            "document_id": "invalid-document-id",
            "version_id": "invalid-version-id",
            "page_number": 1,
        }

        results = retrieve_assets_for_citations(
            db=db,
            citations=[invalid_citation],
        )

        assert results == []

        print("Invalid UUIDs were safely ignored.")
        print("TEST 4 PASSED")

        # --------------------------------------------------
        # TEST 5: Invalid page numbers
        # --------------------------------------------------

        print("\nTEST 5: Invalid page numbers")
        print("-" * 70)

        invalid_page_citations = []

        for page_number in [None, 0, -1, True, "7", 7.5]:
            invalid_page_citations.append({
                "document_id": str(existing_asset.document_id),
                "version_id": str(existing_asset.version_id),
                "page_number": page_number,
            })

        results = retrieve_assets_for_citations(
            db=db,
            citations=invalid_page_citations,
        )

        assert results == []

        print("All invalid page numbers were safely ignored.")
        print("TEST 5 PASSED")

        # --------------------------------------------------
        # TEST 6: Valid citation with no matching assets
        # --------------------------------------------------

        print(
            "\nTEST 6: Citation with no matching document assets"
        )
        print("-" * 70)

        citation_without_assets = {
            "source_id": "S3",
            "document_id": str(uuid.uuid4()),
            "version_id": str(uuid.uuid4()),
            "page_number": 1,
        }

        results = retrieve_assets_for_citations(
            db=db,
            citations=[citation_without_assets],
        )

        assert results == []

        print("No matching assets returned an empty list.")
        print("TEST 6 PASSED")


        # --------------------------------------------------
        # TEST 7: Prefer PNG over JPX duplicates
        # --------------------------------------------------

        print("\nTEST 7: PNG preference over JPX duplicates")
        print("-" * 70)

        all_assets = (
            db.query(DocumentAsset)
            .filter(
                DocumentAsset.document_id
                == existing_asset.document_id,
                DocumentAsset.version_id
                == existing_asset.version_id,
                DocumentAsset.page_number
                == existing_asset.page_number,
            )
            .all()
        )

        from pathlib import PurePath

        png_stems = {
            PurePath(asset.file_name).stem.lower()
            for asset in all_assets
            if PurePath(asset.file_name).suffix.lower() == ".png"
        }

        jpx_assets_with_png = [
            asset
            for asset in all_assets
            if (
                PurePath(asset.file_name).suffix.lower()
                in {".jpx", ".jp2"}
                and PurePath(asset.file_name).stem.lower()
                in png_stems
            )
        ]

        results = retrieve_assets_for_citations(
            db=db,
            citations=[citation],
        )

        returned_names = {
            asset["file_name"].lower()
            for asset in results
        }

        print(f"PNG files on page: {len(png_stems)}")
        print(
            "JPX/JP2 files with PNG counterparts: "
            f"{len(jpx_assets_with_png)}"
        )

        for asset in jpx_assets_with_png:
            assert asset.file_name.lower() not in returned_names, (
                f"JPX duplicate was returned: {asset.file_name}"
            )

        print("JPX duplicates with PNG counterparts were excluded.")

        # JPX without a PNG counterpart must remain available.
        for asset in all_assets:
            suffix = PurePath(asset.file_name).suffix.lower()

            if suffix in {".jpx", ".jp2"}:
                stem = PurePath(asset.file_name).stem.lower()

                if stem not in png_stems:
                    assert asset.file_name.lower() in returned_names, (
                        f"JPX without PNG counterpart was excluded: "
                        f"{asset.file_name}"
                    )

        print("JPX assets without PNG counterparts are retained.")
        print("TEST 7 PASSED")

        # --------------------------------------------------
        # FINAL SUMMARY
        # --------------------------------------------------

        print("\n" + "=" * 70)
        print("ALL ASSET RETRIEVAL TESTS PASSED")
        print("=" * 70)

    finally:
        db.close()


if __name__ == "__main__":
    main()
