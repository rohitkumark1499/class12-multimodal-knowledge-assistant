
from app.db.database import SessionLocal
from app.services.answer_service import answer_student_question
from app.services.qdrant_service import get_qdrant_service


def main():
    print("=" * 70)
    print("ANSWER SERVICE END-TO-END TEST")
    print("=" * 70)

    db = SessionLocal()
    qdrant_service = get_qdrant_service()

    try:
        question = (
            "What are the characteristics of phylum Arthropoda?"
        )

        print("\nQUESTION")
        print("-" * 70)
        print(question)

        result = answer_student_question(
            db=db,
            question=question,
            top_k=5,
        )

        # --------------------------------------------------
        # TEST 1: Validate response structure
        # --------------------------------------------------

        print("\nTEST 1: Response structure")
        print("-" * 70)

        required_keys = {
            "answer",
            "answerable",
            "citations",
            "images",
            "provider",
            "model",
        }

        assert required_keys.issubset(result.keys()), (
            "Answer response is missing required fields."
        )

        assert isinstance(result["answer"], str)
        assert isinstance(result["answerable"], bool)
        assert isinstance(result["citations"], list)
        assert isinstance(result["images"], list)

        print("All required response fields are present.")
        print("TEST 1 PASSED")

        # --------------------------------------------------
        # TEST 2: Validate generated answer
        # --------------------------------------------------

        print("\nTEST 2: Generated answer")
        print("-" * 70)

        print(f"Answerable: {result['answerable']}")
        print(f"Provider: {result['provider']}")
        print(f"Model: {result['model']}")

        print("\nGenerated Answer:")
        print(result["answer"])

        assert result["answer"].strip(), (
            "Generated answer is empty."
        )

        if result["answerable"]:
            assert result["citations"], (
                "Answer is marked answerable but has no citations."
            )
        else:
            assert not result["citations"], (
                "Abstained answer should not contain citations."
            )

        print("TEST 2 PASSED")

        # --------------------------------------------------
        # TEST 3: Validate citation metadata
        # --------------------------------------------------

        print("\nTEST 3: Citation validation")
        print("-" * 70)

        for index, citation in enumerate(
            result["citations"],
            start=1,
        ):
            print(f"\nCitation {index}")
            print(f"Source ID: {citation['source_id']}")
            print(f"Document: {citation['document_title']}")
            print(f"File: {citation['file_name']}")
            print(f"Page: {citation['page_number']}")
            print(f"Chapter: {citation['chapter_title']}")
            print(f"Section: {citation['section_title']}")
            print(f"Chunk ID: {citation['chunk_id']}")

            supporting_passage = citation.get(
                "supporting_passage"
            )

            print("\nSupporting Passage:")
            print(supporting_passage)

            assert citation.get("document_id")
            assert citation.get("version_id")
            assert citation.get("chunk_id")
            assert citation.get("source_id")
            assert supporting_passage and supporting_passage.strip()

            assert citation.get("source_start_offset") is not None
            assert citation.get("source_end_offset") is not None

            assert (
                citation["source_start_offset"]
                <= citation["source_end_offset"]
            )

        if result["answerable"]:
            assert len(result["citations"]) > 0

        print("\nTEST 3 PASSED")

        # --------------------------------------------------
        # TEST 4: Validate image attachments
        # --------------------------------------------------

        print("\nTEST 4: Image attachments")
        print("-" * 70)

        print(f"Total images returned: {len(result['images'])}")

        image_ids = []

        for index, image in enumerate(
            result["images"],
            start=1,
        ):
            print(f"\nImage {index}")
            print(f"Asset ID: {image['asset_id']}")
            print(f"File: {image['file_name']}")
            print(f"Type: {image['asset_type']}")
            print(f"Page: {image['page_number']}")
            print(f"Image URL: {image['image_url']}")

            print("Matched Citations:")

            for matched_citation in image["matched_citations"]:
                print(
                    f"  Source: {matched_citation['source_id']}"
                )
                print(
                    f"  Chunk: {matched_citation['chunk_id']}"
                )
                print(
                    f"  Section: "
                    f"{matched_citation['section_title']}"
                )

            image_ids.append(image["asset_id"])

            assert image["image_url"].startswith(
                "/api/v1/assets/"
            )

            assert image["asset_id"]
            assert image["file_name"]
            assert image["matched_citations"]

        assert len(image_ids) == len(set(image_ids)), (
            "Duplicate image assets found in the response."
        )

        if not result["answerable"]:
            assert result["images"] == [], (
                "Images should not be returned for an abstained answer."
            )

        print("\nImage attachment structure is valid.")
        print("TEST 4 PASSED")

        # --------------------------------------------------
        # TEST 5: Validate image-citation relationships
        # --------------------------------------------------

        print(
            "\nTEST 5: Image and citation relationships"
        )
        print("-" * 70)

        citation_source_ids = {
            citation["source_id"]
            for citation in result["citations"]
        }

        for image in result["images"]:
            for matched_citation in image["matched_citations"]:
                assert (
                    matched_citation["source_id"]
                    in citation_source_ids
                ), (
                    "Image references a citation "
                    "not present in the answer."
                )

        print("All image references belong to returned citations.")
        print("TEST 5 PASSED")

        # --------------------------------------------------
        # FINAL SUMMARY
        # --------------------------------------------------

        print("\n" + "=" * 70)
        print("ANSWER SERVICE END-TO-END TEST COMPLETED")
        print("=" * 70)

        print(f"Answerable: {result['answerable']}")
        print(f"Citations: {len(result['citations'])}")
        print(f"Images: {len(result['images'])}")

        print("\nNote:")
        print(
            "Zero images is valid when the cited pages "
            "do not contain matching document assets."
        )

    finally:
        db.close()
        qdrant_service.close()


if __name__ == "__main__":
    main()
