
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.message import Message


def create_message(db: Session, message_data: dict):
    try:
        message = Message(**message_data)
        db.add(message)
        db.commit()
        db.refresh(message)
        return message
    except Exception:
        db.rollback()
        raise


def get_message_by_id(db: Session, message_id):
    return db.get(Message, message_id)


def get_messages_by_conversation(db: Session, conversation_id):
    statement = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
    )
    return list(db.scalars(statement).all())


def delete_message(db: Session, message_id):
    message = get_message_by_id(db, message_id)

    if message is None:
        return None

    try:
        db.delete(message)
        db.commit()
        return message
    except Exception:
        db.rollback()
        raise
