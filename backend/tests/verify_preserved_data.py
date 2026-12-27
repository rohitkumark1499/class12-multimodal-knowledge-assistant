
from sqlalchemy import text
from app.db.database import SessionLocal


def main():
    db = SessionLocal()

    try:
        print("\nPRESERVED DATA VERIFICATION")
        print("=" * 55)

        tables = [
            "users",
            "roles",
            "subjects",
            "conversations",
            "messages",
        ]

        for table in tables:
            count = db.execute(
                text(f"SELECT COUNT(*) FROM cka.{table}")
            ).scalar_one()

            print(f"{table}: {count}")

        # Check whether message_citations exists.
        citation_table_exists = db.execute(
            text("""
                SELECT to_regclass('cka.message_citations')
            """)
        ).scalar_one()

        if citation_table_exists:
            count = db.execute(
                text("SELECT COUNT(*) FROM cka.message_citations")
            ).scalar_one()

            print(f"message_citations: {count}")
        else:
            print("message_citations: table not found")

        print("\nPRESERVED DATA CHECK COMPLETED")

    finally:
        db.close()


if __name__ == "__main__":
    main()
