
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation


def create_conversation(db: Session, conversation_data: dict):
    try:
        conversation = Conversation(**conversation_data)
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return conversation
    except Exception:
        db.rollback()
        raise


def get_conversation_by_id(db: Session, conversation_id):
    return db.get(Conversation, conversation_id)


def get_conversations_by_user(db: Session, user_id):
    statement = (
        select(Conversation)
        .where(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
    )
    return list(db.scalars(statement).all())


def get_active_conversations_by_user(db: Session, user_id):
    statement = (
        select(Conversation)
        .where(
            Conversation.user_id == user_id,
            Conversation.is_active.is_(True)
        )
        .order_by(Conversation.updated_at.desc())
    )
    return list(db.scalars(statement).all())


def update_conversation(db: Session, conversation_id, update_data: dict):
    conversation = get_conversation_by_id(db, conversation_id)

    if conversation is None:
        return None

    allowed_fields = ["title", "is_active"]

    try:
        for key, value in update_data.items():
            if key in allowed_fields:
                setattr(conversation, key, value)

        db.commit()
        db.refresh(conversation)
        return conversation
    except Exception:
        db.rollback()
        raise


def delete_conversation(db: Session, conversation_id):
    conversation = get_conversation_by_id(db, conversation_id)

    if conversation is None:
        return None

    try:
        db.delete(conversation)
        db.commit()
        return conversation
    except Exception:
        db.rollback()
        raise
