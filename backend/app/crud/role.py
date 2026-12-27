
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.role import Role


def create_role(db: Session, role_data: dict):
    role = Role(**role_data)

    db.add(role)
    db.commit()
    db.refresh(role)

    return role


def get_role_by_id(db: Session, role_id):
    return db.get(Role, role_id)


def get_role_by_name(db: Session, name: str):
    statement = select(Role).where(Role.name == name)
    return db.scalar(statement)


def get_all_roles(db: Session):
    statement = select(Role).order_by(Role.name)
    return list(db.scalars(statement).all())


def update_role(db: Session, role_id, update_data: dict):
    role = get_role_by_id(db, role_id)

    if role is None:
        return None

    for key, value in update_data.items():
        if key != "id" and hasattr(type(role), key):
            setattr(role, key, value)

    db.commit()
    db.refresh(role)

    return role


def delete_role(db: Session, role_id):
    role = get_role_by_id(db, role_id)

    if role is None:
        return None

    db.delete(role)
    db.commit()

    return role
