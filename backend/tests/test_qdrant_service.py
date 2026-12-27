from app.services.qdrant_service import (
    COLLECTION_NAME,
    VECTOR_SIZE,
    get_qdrant_service,
)


def main():
    print("=" * 60)
    print("QDRANT SERVICE TEST")
    print("=" * 60)

    service = get_qdrant_service()

    try:
        print("\nCreating or validating collection...")
        service.create_collection()

        collections = service.client.get_collections().collections
        collection_names = [
            collection.name for collection in collections
        ]

        print("\nAvailable collections:", collection_names)
        assert COLLECTION_NAME in collection_names

        info = service.client.get_collection(COLLECTION_NAME)

        print("\nCollection configuration:")
        print("Vector size:", info.config.params.vectors.size)
        print("Distance:", info.config.params.vectors.distance)

        assert info.config.params.vectors.size == VECTOR_SIZE

        count = service.get_collection_count()
        print("\nExisting point count:", count)

        print("\nQDRANT SERVICE TEST PASSED")

    finally:
        service.close()


if __name__ == "__main__":
    main()