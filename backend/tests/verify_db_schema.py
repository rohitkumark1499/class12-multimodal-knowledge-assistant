
from sqlalchemy import inspect

from app.db.database import engine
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


SCHEMA = "cka"


def verify_database_schema():
    inspector = inspect(engine)

    expected_tables = set(Base.metadata.tables.keys())

    database_tables = {
        f"{SCHEMA}.{table_name}"
        for table_name in inspector.get_table_names(schema=SCHEMA)
    }

    print("\nDATABASE SCHEMA VERIFICATION")
    print("=" * 60)

    print("\n1. TABLE VERIFICATION")
    print("-" * 60)

    missing_tables = expected_tables - database_tables
    unexpected_tables = database_tables - expected_tables

    for table in sorted(expected_tables):
        status = "FOUND" if table in database_tables else "MISSING"
        print(f"{table:<35} {status}")

    if missing_tables:
        print("\nMissing tables:", missing_tables)

    if unexpected_tables:
        print("\nUnexpected tables:", unexpected_tables)

    print("\n2. COLUMN VERIFICATION")
    print("-" * 60)

    column_errors = []

    for table_key, model_table in Base.metadata.tables.items():
        table_name = model_table.name

        db_columns = {
            column["name"]: column
            for column in inspector.get_columns(
                table_name,
                schema=SCHEMA,
            )
        }

        model_columns = {
            column.name: column
            for column in model_table.columns
        }

        missing_columns = set(model_columns) - set(db_columns)
        unexpected_columns = set(db_columns) - set(model_columns)

        print(f"\nTable: {table_key}")

        if not missing_columns and not unexpected_columns:
            print("  Column names: MATCH")
        else:
            if missing_columns:
                print("  Missing in database:", sorted(missing_columns))
            if unexpected_columns:
                print("  Unexpected in database:", sorted(unexpected_columns))

        for column_name in sorted(set(model_columns) & set(db_columns)):
            model_column = model_columns[column_name]
            db_column = db_columns[column_name]

            model_nullable = model_column.nullable
            db_nullable = db_column.get("nullable")

            if model_nullable != db_nullable:
                message = (
                    f"{table_key}.{column_name}: "
                    f"model nullable={model_nullable}, "
                    f"database nullable={db_nullable}"
                )
                column_errors.append(message)
                print(f"  NULLABILITY MISMATCH: {message}")

    print("\n3. PRIMARY KEY VERIFICATION")
    print("-" * 60)

    pk_errors = []

    for table_key, model_table in Base.metadata.tables.items():
        db_pk = set(
            inspector.get_pk_constraint(
                model_table.name,
                schema=SCHEMA,
            ).get("constrained_columns") or []
        )

        model_pk = {
            column.name
            for column in model_table.primary_key.columns
        }

        if db_pk == model_pk:
            print(f"{table_key}: MATCH")
        else:
            message = (
                f"{table_key}: model={sorted(model_pk)}, "
                f"database={sorted(db_pk)}"
            )
            pk_errors.append(message)
            print(f"{message}")

    print("\n4. FOREIGN KEY VERIFICATION")
    print("-" * 60)

    fk_errors = []

    for table_key, model_table in Base.metadata.tables.items():
        db_fks = inspector.get_foreign_keys(
            model_table.name,
            schema=SCHEMA,
        )

        model_fks = []

        for fk in model_table.foreign_keys:
            model_fks.append(
                (
                    fk.parent.name,
                    fk.column.table.fullname,
                    fk.column.name,
                    fk.ondelete.upper() if fk.ondelete else None,
                )
            )

        db_fk_set = {
            (
                fk["constrained_columns"][0],
                f'{fk["referred_schema"] or SCHEMA}.{fk["referred_table"]}',
                fk["referred_columns"][0],
                (
                    fk.get("options", {}).get("ondelete", "").upper()
                    or None
                ),
            )
            for fk in db_fks
        }

        model_fk_set = set(model_fks)

        if db_fk_set == model_fk_set:
            print(f"{table_key}: MATCH")
        else:
            print(f"{table_key}: MISMATCH")
            print("  Model:", model_fk_set)
            print("  Database:", db_fk_set)
            fk_errors.append(table_key)

    print("\n5. INDEX VERIFICATION")
    print("-" * 60)

    index_errors = []

    for table_key, model_table in Base.metadata.tables.items():
        db_indexes = {
            index["name"]
            for index in inspector.get_indexes(
                model_table.name,
                schema=SCHEMA,
            )
        }

        model_indexes = {
            index.name
            for index in model_table.indexes
            if index.name
        }

        if model_indexes.issubset(db_indexes):
            print(f"{table_key}: MATCH")
        else:
            missing = model_indexes - db_indexes
            print(f"{table_key}: MISSING INDEXES {sorted(missing)}")
            index_errors.append(table_key)

    print("\n6. FINAL SUMMARY")
    print("=" * 60)

    print("Expected tables:", len(expected_tables))
    print("Database tables:", len(database_tables))
    print("Missing tables:", len(missing_tables))
    print("Unexpected tables:", len(unexpected_tables))
    print("Column mismatches:", len(column_errors))
    print("Primary key mismatches:", len(pk_errors))
    print("Foreign key mismatches:", len(fk_errors))
    print("Index mismatches:", len(index_errors))

    if not any([
        missing_tables,
        unexpected_tables,
        column_errors,
        pk_errors,
        fk_errors,
        index_errors,
    ]):
        print("\nSCHEMA VERIFICATION PASSED")
    else:
        print("\nSCHEMA VERIFICATION FOUND DIFFERENCES")

    print("=" * 60)


if __name__ == "__main__":
    verify_database_schema()
