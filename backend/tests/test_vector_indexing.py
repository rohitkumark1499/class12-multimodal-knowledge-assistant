
from app.services.vector_indexing import index_all_chunks
from app.services.qdrant_service import get_qdrant_service


def main():
    print("=" * 60)
    print("VECTOR INDEXING TEST")
    print("=" * 60)

    qdrant_service = get_qdrant_service()

    try:
        result = index_all_chunks()

        print("\nINDEXING RESULT")
        print("-" * 60)

        for key, value in result.items():
            print(f"{key}: {value}")

        # Validate indexing totals.
        assert result["total_chunks"] == result["indexed_chunks"], (
            "Total chunks and indexed chunks do not match."
        )

        # Validate Qdrant point count.
        assert (
            result["qdrant_point_count"]
            >= result["indexed_chunks"]
        ), (
            "Qdrant point count is lower than the indexed chunk count."
        )

        print("\nVECTOR INDEXING TEST PASSED")

    finally:
        qdrant_service.close()


if __name__ == "__main__":
    main()
