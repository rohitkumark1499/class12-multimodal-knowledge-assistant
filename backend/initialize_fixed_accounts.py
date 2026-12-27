from app.db.database import SessionLocal
from app.services.auth_service import initialize_fixed_accounts


def main():
    db = SessionLocal()

    try:
        results = initialize_fixed_accounts(db)

        print("\n========== FIXED ACCOUNT INITIALIZATION ==========")

        for result in results:
            print(result)

        print("\nInitialization completed successfully.")

    except Exception as error:
        print(f"Initialization failed: {error}")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()