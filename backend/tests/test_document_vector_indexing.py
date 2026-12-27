
from uuid import UUID

from qdrant_client.models import Filter, FieldCondition, MatchValue

from app.db.database import SessionLocal
from app.services.vector_indexing import index_document_chunks
from app.services.qdrant_service import get_qdrant_service


DOCUMENTS = [
    {
        "name": "Animal Kingdom",
        "document_id": UUID("ae89359c-94f8-475b-9cbe-28e9f4f7b7a9"),
        "version_id": UUID("3fa01496-6871-4603-b3b2-131dd7a98ca2"),
        "expected_chunks": 24,
    },
    {
        "name": "Coordination Compounds",
        "document_id": UUID("d393e841-23e7-4cf4-9dfd-05657fd32b22"),
        "version_id": UUID("c54c7868-9a3e-4e17-8fb0-646e8ee9f446"),
        "expected_chunks": 45,
    },
]


def get_document_point_count(qdrant_service, document_id):
    result = qdrant_service.client.count(
        collection_name=qdrant_service.collection_name,
        count_filter=Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=str(document_id)),
                )
            ]
        ),
        exact=True,
    )

    return result.count


def run_test():
    db = SessionLocal()
    qdrant_service = get_qdrant_service()

    total_passed = 0
    total_failed = 0

    try:
        qdrant_service.create_collection()

        print("\nDOCUMENT VECTOR INDEXING TEST")
        print("=" * 55)

        initial_total = qdrant_service.get_collection_count()

        print(f"Initial Qdrant points: {initial_total}")

        for document in DOCUMENTS:
            name = document["name"]
            document_id = document["document_id"]
            version_id = document["version_id"]
            expected = document["expected_chunks"]

            print(f"\nTesting: {name}")
            print("-" * 55)

            # First indexing
            first_result = index_document_chunks(
                db=db,
                document_id=document_id,
                version_id=version_id,
            )

            first_count = get_document_point_count(
                qdrant_service,
                document_id,
            )

            first_pass = (
                first_result["indexed_chunks"] == expected
                and first_count == expected
            )

            print(
                f"First indexing: "
                f"{first_result['indexed_chunks']} chunks"
            )
            print(f"Qdrant document points: {first_count}")

            if first_pass:
                print("PASS: Initial indexing")
                total_passed += 1
            else:
                print("FAIL: Initial indexing")
                total_failed += 1

            # Repeat indexing to verify idempotency
            second_result = index_document_chunks(
                db=db,
                document_id=document_id,
                version_id=version_id,
            )

            second_count = get_document_point_count(
                qdrant_service,
                document_id,
            )

            repeat_pass = (
                second_result["indexed_chunks"] == expected
                and second_count == expected
                and second_count == first_count
            )

            print(
                f"Repeated indexing: "
                f"{second_result['indexed_chunks']} chunks"
            )
            print(f"Qdrant document points after repeat: {second_count}")

            if repeat_pass:
                print("PASS: Idempotent indexing")
                total_passed += 1
            else:
                print("FAIL: Idempotent indexing")
                total_failed += 1

        final_total = qdrant_service.get_collection_count()

        print("\n" + "=" * 55)
        print("FINAL RESULTS")
        print("=" * 55)

        print(f"Initial Qdrant points: {initial_total}")
        print(f"Final Qdrant points:   {final_total}")
        print(f"Tests passed:          {total_passed}")
        print(f"Tests failed:          {total_failed}")

        expected_target_total = sum(
            document["expected_chunks"]
            for document in DOCUMENTS
        )

        print(f"Expected target points: {expected_target_total}")

        if total_failed == 0:
            print("\nALL DOCUMENT INDEXING CHECKS PASSED")
        else:
            print("\nSOME DOCUMENT INDEXING CHECKS FAILED")

        if final_total < expected_target_total:
            print(
                "WARNING: Global Qdrant count is lower than "
                "the expected target document count."
            )

    finally:
        db.close()
        qdrant_service.close()


if __name__ == "__main__":
    run_test()
