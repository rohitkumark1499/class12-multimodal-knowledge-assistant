import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class DocumentAsset(Base):
    __tablename__ = "document_assets"

    __table_args__ = (
        CheckConstraint(
            "asset_type IN ('image', 'diagram', 'chart', 'figure')",
            name="chk_asset_type",
        ),
        Index("idx_assets_document", "document_id"),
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

    asset_type: Mapped[str] = mapped_column(String(30), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_order: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    document: Mapped["Document"] = relationship(back_populates="assets")
    version: Mapped["DocumentVersion"] = relationship(back_populates="assets")