
from app.db.database import SessionLocal
from app.crud.user import (
    create_user,
    get_user_by_id,
    get_user_by_email,
    update_user,
    deactivate_user,
    activate_user,
    delete_user,
)

db = SessionLocal()

try:
    print("\n1. CREATE USER")

    user_data = {
        "full_name": "CRUD Test Student",
        "email": "crud.test.student@example.com",
        "password_hash": "test_hashed_password",
        "role_id": "974f000f-971f-49bb-8c64-827c8c552c3e",
    }

    user = create_user(db, user_data)
    print("Created:", user.id, user.full_name)

    print("\n2. GET USER BY ID")

    fetched_user = get_user_by_id(db, user.id)
    print("Found:", fetched_user.full_name)

    print("\n3. GET USER BY EMAIL")

    fetched_user = get_user_by_email(
        db, "crud.test.student@example.com"
    )
    print("Found:", fetched_user.email)

    print("\n4. UPDATE USER")

    updated_user = update_user(
        db,
        user.id,
        {"full_name": "Updated Test Student"}
    )
    print("Updated:", updated_user.full_name)

    print("\n5. DEACTIVATE USER")

    deactivated_user = deactivate_user(db, user.id)
    print("Active:", deactivated_user.is_active)

    print("\n6. ACTIVATE USER")

    activated_user = activate_user(db, user.id)
    print("Active:", activated_user.is_active)

    print("\n7. DELETE USER")

    deleted_user = delete_user(db, user.id)
    print("Deleted:", deleted_user.email)

    print("\nALL USER CRUD TESTS COMPLETED")

except Exception as error:
    print("\nTEST FAILED:", error)
    raise

finally:
    db.close()
