
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document_asset import DocumentAsset


def create_document_asset(db: Session, asset_data: dict):
    try:
        asset = DocumentAsset(**asset_data)
        db.add(asset)
        db.commit()
        db.refresh(asset)
        return asset
    except Exception:
        db.rollback()
        raise


def get_document_asset_by_id(db: Session, asset_id):
    return db.get(DocumentAsset, asset_id)


def get_assets_by_document(db: Session, document_id):
    statement = (
        select(DocumentAsset)
        .where(DocumentAsset.document_id == document_id)
        .order_by(DocumentAsset.source_order)
    )
    return list(db.scalars(statement).all())


def get_assets_by_version(db: Session, version_id):
    statement = (
        select(DocumentAsset)
        .where(DocumentAsset.version_id == version_id)
        .order_by(DocumentAsset.source_order)
    )
    return list(db.scalars(statement).all())


def delete_document_asset(db: Session, asset_id):
    asset = get_document_asset_by_id(db, asset_id)

    if asset is None:
        return None

    try:
        db.delete(asset)
        db.commit()
        return asset
    except Exception:
        db.rollback()
        raise
