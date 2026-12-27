
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.subject import Subject


def create_subject(db: Session, subject_data: dict):
    subject = Subject(**subject_data)

    db.add(subject)
    db.commit()
    db.refresh(subject)

    return subject


def get_subject_by_id(db: Session, subject_id):
    return db.get(Subject, subject_id)


def get_subject_by_name(db: Session, name: str):
    statement = select(Subject).where(Subject.name == name)
    return db.scalar(statement)


def get_subject_by_code(db: Session, code: str):
    statement = select(Subject).where(Subject.code == code)
    return db.scalar(statement)


def get_all_subjects(db: Session):
    statement = select(Subject).order_by(Subject.name)
    return list(db.scalars(statement).all())


def get_active_subjects(db: Session):
    statement = select(Subject).where(Subject.is_active.is_(True))
    return list(db.scalars(statement).all())


def update_subject(db: Session, subject_id, update_data: dict):
    subject = get_subject_by_id(db, subject_id)

    if subject is None:
        return None

    for key, value in update_data.items():
        if key != "id" and hasattr(type(subject), key):
            setattr(subject, key, value)

    db.commit()
    db.refresh(subject)

    return subject


def delete_subject(db: Session, subject_id):
    subject = get_subject_by_id(db, subject_id)

    if subject is None:
        return None

    db.delete(subject)
    db.commit()

    return subject
