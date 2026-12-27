
from app.db.database import SessionLocal
from app.services.retrieval_service import retrieve_relevant_chunks
from app.services.qdrant_service import get_qdrant_service


def main():
    print("=" * 60)
    print("RETRIEVAL SERVICE TEST")
    print("=" * 60)

    db = SessionLocal()
    qdrant_service = get_qdrant_service()

    try:
        query = "What are the different types of animal tissues?"

        results = retrieve_relevant_chunks(
            db=db,
            query=query,
            top_k=5,
        )

        print("\nQUERY")
        print("-" * 60)
        print(query)

        print("\nRETRIEVAL RESULTS")
        print("-" * 60)

        for index, result in enumerate(results, start=1):
            print(f"\nResult {index}")
            print(f"Document: {result['document_title']}")
            print(f"File: {result['file_name']}")
            print(f"Page: {result['page_number']}")
            print(f"Chapter: {result['chapter_title']}")
            print(f"Section: {result['section_title']}")
            print(
                f"Similarity: "
                f"{result['similarity_score']:.4f}"
            )
            print(f"Chunk ID: {result['chunk_id']}")
            print("\nChunk text:")
            print(result["chunk_text"][:1000])

        assert len(results) > 0, (
            "No relevant chunks were retrieved."
        )

        assert len(results) <= 5

        assert all(
            result["chunk_text"].strip()
            for result in results
        ), "A retrieved chunk has empty text."

        scores = [
            result["similarity_score"]
            for result in results
        ]

        assert scores == sorted(
            scores,
            reverse=True,
        ), "Results are not in descending relevance order."

        print("\nRETRIEVAL SERVICE TEST PASSED")

    finally:
        db.close()
        qdrant_service.close()


if __name__ == "__main__":
    main()
