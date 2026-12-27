
import numpy as np

from app.services.embedding_service import get_embedding_service


def main():
    print("=" * 60)
    print("EMBEDDING SERVICE TEST")
    print("=" * 60)

    service = get_embedding_service()

    print(f"\nModel: {service.model_name}")
    print(f"Embedding dimension: {service.embedding_dimension}")

    document_texts = [
        "The cell is the basic structural and functional unit of life.",
        "Photosynthesis is the process by which green plants prepare food.",
        "Newton's first law of motion is also called the law of inertia.",
    ]

    print("\nGenerating document embeddings...")

    document_embeddings = service.encode_documents(document_texts)

    print("Document embedding shape:", document_embeddings.shape)
    print("Document embedding dtype:", document_embeddings.dtype)

    assert document_embeddings.shape == (3, 384)
    assert np.isfinite(document_embeddings).all()

    document_norms = np.linalg.norm(document_embeddings, axis=1)

    print("Document vector norms:", document_norms)

    assert np.allclose(document_norms, 1.0, atol=1e-5)

    query = "What is the basic unit of life?"

    print("\nGenerating query embedding...")

    query_embedding = service.encode_query(query)

    print("Query embedding shape:", query_embedding.shape)
    print("Query embedding dtype:", query_embedding.dtype)

    assert query_embedding.shape == (384,)
    assert np.isfinite(query_embedding).all()
    assert np.isclose(
        np.linalg.norm(query_embedding),
        1.0,
        atol=1e-5,
    )

    print("\nCalculating cosine similarities...")

    similarities = document_embeddings @ query_embedding

    for index, similarity in enumerate(similarities):
        print(
            f"Document {index + 1}: "
            f"{similarity:.4f} - {document_texts[index]}"
        )

    best_match = int(np.argmax(similarities))

    print("\nBest matching document:")
    print(document_texts[best_match])

    assert best_match == 0

    print("\nALL EMBEDDING TESTS PASSED")


if __name__ == "__main__":
    main()
