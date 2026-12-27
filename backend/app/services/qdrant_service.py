
from functools import lru_cache
from pathlib import Path
from typing import Any
import uuid

from qdrant_client import QdrantClient, models

from app.core.config import BACKEND_DIR


COLLECTION_NAME = "class12_knowledge"
VECTOR_SIZE = 384
DISTANCE = models.Distance.COSINE

QDRANT_STORAGE_PATH = BACKEND_DIR / "storage" / "qdrant"


class QdrantService:
    """
    Manages the local persistent Qdrant vector database.

    PostgreSQL remains the source of truth.
    Qdrant stores vector representations and retrieval metadata.
    """

    def __init__(self) -> None:
        QDRANT_STORAGE_PATH.mkdir(parents=True, exist_ok=True)

        self.client = QdrantClient(
            path=str(QDRANT_STORAGE_PATH)
        )

        self.collection_name = COLLECTION_NAME

    def create_collection(self) -> None:
        """
        Create the collection if it does not exist.

        Existing collections are validated and never deleted.
        """

        collections = self.client.get_collections().collections

        collection_exists = any(
            collection.name == self.collection_name
            for collection in collections
        )

        if not collection_exists:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(
                    size=VECTOR_SIZE,
                    distance=DISTANCE,
                ),
            )

            print(
                f"Created Qdrant collection: "
                f"{self.collection_name}"
            )
            return

        collection_info = self.client.get_collection(
            collection_name=self.collection_name
        )

        vector_config = collection_info.config.params.vectors

        if isinstance(vector_config, dict):
            raise ValueError(
                "Named vectors are not supported by this "
                "POC configuration. Expected one unnamed vector."
            )

        if vector_config.size != VECTOR_SIZE:
            raise ValueError(
                f"Collection dimension mismatch. "
                f"Expected {VECTOR_SIZE}, "
                f"found {vector_config.size}."
            )

        if vector_config.distance != DISTANCE:
            raise ValueError(
                f"Collection distance mismatch. "
                f"Expected {DISTANCE}, "
                f"found {vector_config.distance}."
            )

        print(
            f"Qdrant collection already exists and is valid: "
            f"{self.collection_name}"
        )

    def upsert_points(
        self,
        chunks: list[dict[str, Any]],
        embeddings: list[list[float]],
    ) -> None:
        """
        Insert or update document vectors in Qdrant.

        Each chunk must contain:
        - qdrant_point_id
        - id
        - document_id
        - version_id
        - subject_id
        - chunk_index
        - page_number
        - chapter_title
        - section_title
        - section_path
        - source_order
        """

        if not chunks:
            raise ValueError("No chunks supplied for indexing.")

        if len(chunks) != len(embeddings):
            raise ValueError(
                "Number of chunks and embeddings must match."
            )

        points = []

        for chunk, embedding in zip(chunks, embeddings):
            vector = [float(value) for value in embedding]

            if len(vector) != VECTOR_SIZE:
                raise ValueError(
                    f"Invalid vector dimension for chunk "
                    f"{chunk.get('id')}: {len(vector)}"
                )

            point_id = str(chunk["qdrant_point_id"])

            payload = {
                "chunk_id": str(chunk["id"]),
                "document_id": str(chunk["document_id"]),
                "version_id": str(chunk["version_id"]),
                "subject_id": str(chunk["subject_id"]),
                "chunk_index": chunk["chunk_index"],
                "page_number": chunk.get("page_number"),
                "chapter_title": chunk.get("chapter_title"),
                "section_title": chunk.get("section_title"),
                "section_path": chunk.get("section_path"),
                "source_order": chunk.get("source_order"),
            }

            points.append(
                models.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload,
                )
            )

        self.client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True,
        )

    def search(
        self,
        query_embedding: list[float],
        limit: int = 5,
        subject_ids: list[str] | None = None,
    ) -> list[Any]:
        """
        Search for similar chunks.

        If subject_ids are provided, results are restricted
        to documents belonging to those subjects.
        """

        if len(query_embedding) != VECTOR_SIZE:
            raise ValueError(
                f"Query vector must have {VECTOR_SIZE} dimensions."
            )

        if limit <= 0:
            raise ValueError("Search limit must be greater than zero.")

        query_filter = None

        if subject_ids:
            query_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="subject_id",
                        match=models.MatchAny(
                            any=[str(subject_id) for subject_id in subject_ids]
                        ),
                    )
                ]
            )

        response = self.client.query_points(
            collection_name=self.collection_name,
            query=[float(value) for value in query_embedding],
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )

        return response.points

    def get_collection_count(self) -> int:
        """
        Return the exact number of indexed points.
        """

        result = self.client.count(
            collection_name=self.collection_name,
            exact=True,
        )

        return result.count

    def close(self) -> None:
        self.client.close()


@lru_cache(maxsize=1)
def get_qdrant_service() -> QdrantService:
    """
    Return one shared Qdrant service instance per process.
    """

    return QdrantService()
