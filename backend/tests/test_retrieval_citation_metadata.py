
from app.db.database import SessionLocal
from app.services.retrieval_service import retrieve_relevant_chunks
from app.services.qdrant_service import get_qdrant_service


def main():
    print("=" * 70)
    print("RETRIEVAL CITATION METADATA TEST")
    print("=" * 70)

    db = SessionLocal()
    qdrant_service = get_qdrant_service()

    try:
        question = (
            "What are the characteristics of phylum Arthropoda?"
        )

        results = retrieve_relevant_chunks(
            db=db,
            query=question,
            top_k=5,
        )

        assert results, "No relevant chunks retrieved."

        print(f"\nQuestion: {question}")
        print(f"Retrieved chunks: {len(results)}")

        for index, chunk in enumerate(results, start=1):
            print(f"\nChunk {index}")
            print("-" * 70)

            print(f"Document: {chunk['document_title']}")
            print(f"Page: {chunk['page_number']}")
            print(f"Chunk ID: {chunk['chunk_id']}")

            start_offset = chunk["source_start_offset"]
            end_offset = chunk["source_end_offset"]

            print(f"Start offset: {start_offset}")
            print(f"End offset: {end_offset}")

            assert start_offset is not None, (
                f"Chunk {chunk['chunk_id']} has no start offset."
            )

            assert end_offset is not None, (
                f"Chunk {chunk['chunk_id']} has no end offset."
            )

            assert isinstance(start_offset, int)
            assert isinstance(end_offset, int)

            assert start_offset >= 0
            assert end_offset > start_offset

            assert chunk["chunk_text"].strip()

            print("Offset validation: PASSED")

        print("\n" + "=" * 70)
        print("RETRIEVAL CITATION METADATA TEST PASSED")
        print("=" * 70)

    finally:
        db.close()
        qdrant_service.close()


if __name__ == "__main__":
    main()
