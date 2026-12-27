
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.extracted_table import ExtractedTable


def create_extracted_table(db: Session, table_data: dict):
    try:
        extracted_table = ExtractedTable(**table_data)
        db.add(extracted_table)
        db.commit()
        db.refresh(extracted_table)
        return extracted_table
    except Exception:
        db.rollback()
        raise


def get_extracted_table_by_id(db: Session, table_id):
    return db.get(ExtractedTable, table_id)


def get_tables_by_document(db: Session, document_id):
    statement = (
        select(ExtractedTable)
        .where(ExtractedTable.document_id == document_id)
        .order_by(ExtractedTable.table_index)
    )
    return list(db.scalars(statement).all())


def get_tables_by_version(db: Session, version_id):
    statement = (
        select(ExtractedTable)
        .where(ExtractedTable.version_id == version_id)
        .order_by(ExtractedTable.table_index)
    )
    return list(db.scalars(statement).all())


def delete_extracted_table(db: Session, table_id):
    extracted_table = get_extracted_table_by_id(db, table_id)

    if extracted_table is None:
        return None

    try:
        db.delete(extracted_table)
        db.commit()
        return extracted_table
    except Exception:
        db.rollback()
        raise
