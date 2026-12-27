
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


def create_user(db: Session, user_data: dict):
    try:
        user = User(**user_data)
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise


def get_user_by_id(db: Session, user_id):
    return db.get(User, user_id)


def get_user_by_email(db: Session, email: str):
    statement = select(User).where(User.email == email.lower())
    return db.scalar(statement)


def get_all_users(db: Session):
    statement = select(User).order_by(User.created_at.desc())
    return list(db.scalars(statement).all())


def get_users_by_role(db: Session, role_id):
    statement = select(User).where(User.role_id == role_id)
    return list(db.scalars(statement).all())


def update_user(db: Session, user_id, update_data: dict):
    user = get_user_by_id(db, user_id)

    if user is None:
        return None

    allowed_fields = ["full_name", "email", "role_id", "is_active"]

    try:
        for key, value in update_data.items():
            if key in allowed_fields:
                setattr(user, key, value)

        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise


def deactivate_user(db: Session, user_id):
    return update_user(db, user_id, {"is_active": False})


def activate_user(db: Session, user_id):
    return update_user(db, user_id, {"is_active": True})


def delete_user(db: Session, user_id):
    user = get_user_by_id(db, user_id)

    if user is None:
        return None

    try:
        db.delete(user)
        db.commit()
        return user
    except Exception:
        db.rollback()
        raise
