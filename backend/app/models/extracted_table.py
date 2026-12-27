
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ExtractedTable(Base):
    __tablename__ = "extracted_tables"

    __table_args__ = (
        Index(
            "uq_document_table",
            "version_id",
            "table_index",
            unique=True,
        ),
        Index("idx_tables_document", "document_id"),
        {"schema": "cka"},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("cka.documents.id", ondelete="CASCADE"),
        nullable=False,
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("cka.document_versions.id", ondelete="CASCADE"),
        nullable=False,
    )

    page_number: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    table_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    table_title: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    table_content: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )

    source_order: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    document: Mapped["Document"] = relationship(
        back_populates="extracted_tables",
    )

    version: Mapped["DocumentVersion"] = relationship(
        back_populates="extracted_tables",
    )
