
from sqlalchemy.orm import configure_mappers

from app.db.base import Base
from app.models import (
    Role,
    User,
    Subject,
    Document,
    DocumentVersion,
    DocumentChunk,
    DocumentAsset,
    ExtractedTable,
    IngestionJob,
    Conversation,
    Message,
)


def test_model_registration():
    expected_tables = {
        "cka.roles",
        "cka.users",
        "cka.subjects",
        "cka.documents",
        "cka.document_versions",
        "cka.document_chunks",
        "cka.document_assets",
        "cka.extracted_tables",
        "cka.ingestion_jobs",
        "cka.conversations",
        "cka.messages",
    }

    registered_tables = set(Base.metadata.tables.keys())

    print("\nREGISTERED TABLES")
    print("-----------------")

    for table_name in sorted(registered_tables):
        print(table_name)

    missing_tables = expected_tables - registered_tables
    unexpected_tables = registered_tables - expected_tables

    assert not missing_tables, f"Missing tables: {missing_tables}"
    assert not unexpected_tables, f"Unexpected tables: {unexpected_tables}"

    print("\nAll 11 models registered successfully!")


def test_relationship_configuration():
    configure_mappers()

    print("\nSQLALCHEMY RELATIONSHIPS")
    print("-----------------------")
    print("All ORM relationships configured successfully!")


if __name__ == "__main__":
    test_model_registration()
    test_relationship_configuration()
