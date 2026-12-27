
from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

from app.core.config import settings


class EmbeddingService:
    """
    Generates normalized document and query embeddings using
    the configured Sentence Transformers model.
    """

    QUERY_INSTRUCTION = (
        "Represent this sentence for searching relevant passages: "
    )

    def __init__(self) -> None:
        self.model_name = settings.embedding_model
        self.batch_size = settings.embedding_batch_size
        self.model = SentenceTransformer(self.model_name)

        self.embedding_dimension = (
            self.model.get_sentence_embedding_dimension()
        )

        if self.embedding_dimension != 384:
            raise ValueError(
                f"Expected embedding dimension 384, "
                f"received {self.embedding_dimension}"
            )

    def encode_documents(
        self,
        texts: list[str],
    ) -> np.ndarray:
        """
        Generate embeddings for document chunks.

        Document text is encoded without a query instruction.
        """

        self._validate_texts(texts)

        embeddings = self.model.encode(
            texts,
            batch_size=self.batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )

        return self._validate_embeddings(embeddings, len(texts))

    def encode_query(self, query: str) -> np.ndarray:
        """
        Generate an embedding for a search query.
        """

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        instructed_query = self.QUERY_INSTRUCTION + query.strip()

        embeddings = self.model.encode(
            [instructed_query],
            batch_size=1,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )

        return self._validate_embeddings(embeddings, 1)[0]

    @staticmethod
    def _validate_texts(texts: list[str]) -> None:
        if not isinstance(texts, list) or not texts:
            raise ValueError("Texts must be a non-empty list.")

        if not all(
            isinstance(text, str) and text.strip()
            for text in texts
        ):
            raise ValueError(
                "Every document text must be a non-empty string."
            )

    def _validate_embeddings(
        self,
        embeddings: np.ndarray,
        expected_count: int,
    ) -> np.ndarray:

        embeddings = np.asarray(embeddings, dtype=np.float32)

        expected_shape = (
            expected_count,
            self.embedding_dimension,
        )

        if embeddings.shape != expected_shape:
            raise ValueError(
                f"Invalid embedding shape: {embeddings.shape}. "
                f"Expected: {expected_shape}"
            )

        if not np.isfinite(embeddings).all():
            raise ValueError("Embeddings contain invalid values.")

        return embeddings


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    """
    Return a shared embedding service instance.

    The model is loaded only once per Python process.
    """

    return EmbeddingService()
