
from collections import Counter
from uuid import UUID

from app.db.database import SessionLocal
from app.services.retrieval_service import retrieve_relevant_chunks
from app.services.qdrant_service import get_qdrant_service


BIOLOGY_ID = UUID(
    "b2895a7b-43ce-4125-b7c8-2b22ad14a886"
)

CHEMISTRY_ID = UUID(
    "c76211fd-98be-4323-b3a4-6e87ad160554"
)

INVALID_SUBJECT_ID = UUID(
    "00000000-0000-0000-0000-000000000001"
)


def validate_subject_results(results, expected_subject_ids):
    expected_ids = {
        str(subject_id)
        for subject_id in expected_subject_ids
    }

    for result in results:
        assert result["subject_id"] in expected_ids, (
            f"Unexpected subject returned: "
            f"{result['subject_name']}"
        )


def validate_similarity_order(results):
    scores = [
        result["similarity_score"]
        for result in results
    ]

    assert scores == sorted(scores, reverse=True), (
        "Results are not sorted by descending similarity."
    )


def get_subject_counts(results):
    return Counter(
        result["subject_id"]
        for result in results
    )


def main():
    print("=" * 65)
    print("SUBJECT-AWARE RETRIEVAL TEST")
    print("=" * 65)

    db = SessionLocal()
    qdrant_service = get_qdrant_service()

    original_search = qdrant_service.search

    try:
        # -------------------------------------------------
        # TEST 1: Biology-only retrieval
        # -------------------------------------------------

        print("\nTEST 1: BIOLOGY ONLY")
        print("-" * 65)

        biology_results = retrieve_relevant_chunks(
            db=db,
            query="What are the different types of animal tissues?",
            top_k=5,
            subject_ids=[BIOLOGY_ID],
        )

        validate_subject_results(
            biology_results,
            [BIOLOGY_ID],
        )

        assert biology_results, (
            "Biology retrieval returned no results."
        )

        assert len(biology_results) <= 5

        for result in biology_results:
            print(
                f"{result['document_title']} | "
                f"{result['subject_name']} | "
                f"Score: {result['similarity_score']:.4f}"
            )

        assert all(
            result["document_title"] == "Animal Kingdom"
            for result in biology_results
        )

        validate_similarity_order(biology_results)

        print("BIOLOGY TEST PASSED")

        # -------------------------------------------------
        # TEST 2: Chemistry-only retrieval
        # -------------------------------------------------

        print("\nTEST 2: CHEMISTRY ONLY")
        print("-" * 65)

        chemistry_results = retrieve_relevant_chunks(
            db=db,
            query=(
                "Explain the bonding and coordination number "
                "in coordination compounds."
            ),
            top_k=5,
            subject_ids=[CHEMISTRY_ID],
        )

        validate_subject_results(
            chemistry_results,
            [CHEMISTRY_ID],
        )

        assert chemistry_results, (
            "Chemistry retrieval returned no results."
        )

        assert len(chemistry_results) <= 5

        for result in chemistry_results:
            print(
                f"{result['document_title']} | "
                f"{result['subject_name']} | "
                f"Score: {result['similarity_score']:.4f}"
            )

        assert all(
            result["document_title"] == "Coordination Compounds"
            for result in chemistry_results
        )

        validate_similarity_order(chemistry_results)

        print("CHEMISTRY TEST PASSED")

        # -------------------------------------------------
        # TEST 3: Balanced multi-subject retrieval
        # -------------------------------------------------

        print("\nTEST 3: BALANCED BIOLOGY + CHEMISTRY")
        print("-" * 65)

        multi_results = retrieve_relevant_chunks(
            db=db,
            query=(
                "Explain important concepts from biology "
                "and coordination chemistry."
            ),
            top_k=10,
            subject_ids=[BIOLOGY_ID, CHEMISTRY_ID],
        )

        validate_subject_results(
            multi_results,
            [BIOLOGY_ID, CHEMISTRY_ID],
        )

        assert multi_results, (
            "Multi-subject retrieval returned no results."
        )

        counts = get_subject_counts(multi_results)

        biology_count = counts[str(BIOLOGY_ID)]
        chemistry_count = counts[str(CHEMISTRY_ID)]

        print("Biology results:", biology_count)
        print("Chemistry results:", chemistry_count)

        assert biology_count == 5, (
            f"Expected 5 Biology results, got {biology_count}."
        )

        assert chemistry_count == 5, (
            f"Expected 5 Chemistry results, got {chemistry_count}."
        )

        assert len(multi_results) == 10

        validate_similarity_order(multi_results)

        print("BALANCED QUOTA TEST PASSED")

        # -------------------------------------------------
        # TEST 4: Fallback when one subject has fewer results
        # -------------------------------------------------

        print("\nTEST 4: MULTI-SUBJECT FALLBACK")
        print("-" * 65)

        def search_with_limited_biology(
            query_embedding,
            limit=5,
            subject_ids=None,
        ):
            results = original_search(
                query_embedding=query_embedding,
                limit=limit,
                subject_ids=subject_ids,
            )

            # Simulate Biology having only one available
            # Qdrant candidate for this test.
            if subject_ids == [str(BIOLOGY_ID)]:
                return results[:1]

            return results

        qdrant_service.search = search_with_limited_biology

        fallback_results = retrieve_relevant_chunks(
            db=db,
            query=(
                "Explain important concepts from biology "
                "and coordination chemistry."
            ),
            top_k=6,
            subject_ids=[BIOLOGY_ID, CHEMISTRY_ID],
        )

        validate_subject_results(
            fallback_results,
            [BIOLOGY_ID, CHEMISTRY_ID],
        )

        fallback_counts = get_subject_counts(fallback_results)

        fallback_biology = fallback_counts[str(BIOLOGY_ID)]
        fallback_chemistry = fallback_counts[str(CHEMISTRY_ID)]

        print("Biology results:", fallback_biology)
        print("Chemistry results:", fallback_chemistry)

        assert fallback_biology == 1, (
            "Expected one Biology result in the fallback test."
        )

        assert fallback_chemistry == 5, (
            "Expected five Chemistry results to fill unused slots."
        )

        assert len(fallback_results) == 6

        validate_similarity_order(fallback_results)

        print("FALLBACK TEST PASSED")

        # Restore the real Qdrant search method.
        qdrant_service.search = original_search

        # -------------------------------------------------
        # TEST 5: Unfiltered retrieval
        # -------------------------------------------------

        print("\nTEST 5: ALL SUBJECTS")
        print("-" * 65)

        all_results = retrieve_relevant_chunks(
            db=db,
            query="Explain important concepts in science.",
            top_k=10,
        )

        assert all_results, (
            "Unfiltered retrieval returned no results."
        )

        assert len(all_results) <= 10

        for result in all_results:
            print(
                f"{result['document_title']} | "
                f"{result['subject_name']}"
            )

        validate_similarity_order(all_results)

        print("UNFILTERED TEST PASSED")

        # -------------------------------------------------
        # TEST 6: Invalid subject ID
        # -------------------------------------------------

        print("\nTEST 6: INVALID SUBJECT ID")
        print("-" * 65)

        try:
            retrieve_relevant_chunks(
                db=db,
                query="Test invalid subject",
                subject_ids=[INVALID_SUBJECT_ID],
            )

            raise AssertionError(
                "Invalid subject ID was accepted."
            )

        except ValueError as exc:
            print("Expected error:", exc)

        print("INVALID SUBJECT TEST PASSED")

        # -------------------------------------------------
        # TEST 7: Inactive subject ID
        # -------------------------------------------------

        print("\nTEST 7: INACTIVE SUBJECT ID")
        print("-" * 65)

        from app.models.subject import Subject

        inactive_subject = (
            db.query(Subject)
            .filter(Subject.is_active.is_(False))
            .first()
        )

        if inactive_subject is None:
            print(
                "SKIPPED: No inactive subjects exist "
                "in the database."
            )
        else:
            try:
                retrieve_relevant_chunks(
                    db=db,
                    query="Test inactive subject",
                    subject_ids=[inactive_subject.id],
                )

                raise AssertionError(
                    "Inactive subject ID was accepted."
                )

            except ValueError as exc:
                print("Expected error:", exc)

            print("INACTIVE SUBJECT TEST PASSED")

        # -------------------------------------------------
        # TEST 8: Empty subject list
        # -------------------------------------------------

        print("\nTEST 8: EMPTY SUBJECT LIST")
        print("-" * 65)

        try:
            retrieve_relevant_chunks(
                db=db,
                query="Test empty subject list",
                subject_ids=[],
            )

            raise AssertionError(
                "Empty subject list was accepted."
            )

        except ValueError as exc:
            print("Expected error:", exc)

        print("EMPTY SUBJECT TEST PASSED")

        print("\n" + "=" * 65)
        print("ALL SUBJECT-AWARE RETRIEVAL TESTS PASSED")
        print("=" * 65)

    finally:
        # Ensure the original method is restored even if
        # an assertion or test fails.
        qdrant_service.search = original_search

        db.close()
        qdrant_service.close()


if __name__ == "__main__":
    main()
