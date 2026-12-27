
from sqlalchemy import text

from app.db.database import engine


def test_database_connection():
    with engine.connect() as connection:
        result = connection.execute(
            text("""
                SELECT
                    current_database(),
                    current_schema(),
                    current_user
            """)
        )

        database, schema, user = result.fetchone()

        print("\nDATABASE CONNECTION SUCCESSFUL")
        print("--------------------------------")
        print(f"Database: {database}")
        print(f"Schema:   {schema}")
        print(f"User:     {user}")


if __name__ == "__main__":
    test_database_connection()

