from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.role import Role
from app.core.security import hash_password


from app.core.security import verify_password


def authenticate_user(db: Session, email: str, password: str):
    """
    Authenticate a user using email and password.

    Returns:
        User object if authentication succeeds.
        None if credentials are invalid or account is inactive.
    """
    email = email.strip().lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if user is None:
        return None

    if not user.is_active:
        return None

    if not verify_password(password, user.password_hash):
        return None

    return user

FIXED_ACCOUNTS = [
    {
        "full_name": "Administrator",
        "email": "admin@example.com",
        "password": "admin@123",
        "role_name": "admin",
    },
    {
        "full_name": "Student",
        "email": "student@example.com",
        "password": "student@123",
        "role_name": "student",
    },
]


def initialize_fixed_accounts(db: Session):
    """
    Create the two fixed accounts if they do not already exist.

    Existing accounts are not overwritten.
    """

    try:
        results = []

        for account in FIXED_ACCOUNTS:

            # Retrieve the required role
            role = db.scalar(
                select(Role).where(
                    Role.name == account["role_name"]
                )
            )

            if role is None:
                raise ValueError(
                    f"Role '{account['role_name']}' does not exist."
                )

            # Check whether the account already exists
            existing_user = db.scalar(
                select(User).where(
                    User.email == account["email"]
                )
            )

            if existing_user:
                if existing_user.role_id != role.id:
                    raise ValueError(
                        f"Existing account {account['email']} "
                        "has an incorrect role."
                    )

                results.append(
                    f"Already exists: {account['email']}"
                )
                continue

            # Create a new account
            user = User(
                full_name=account["full_name"],
                email=account["email"],
                password_hash=hash_password(
                    account["password"]
                ),
                role_id=role.id,
                is_active=True,
            )

            db.add(user)

            results.append(
                f"Created: {account['email']}"
            )

        db.commit()

        return results

    except Exception:
        db.rollback()
        raise