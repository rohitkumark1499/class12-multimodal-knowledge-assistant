
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_student
from app.db.database import get_db
from app.models.user import User
from app.models.conversation import Conversation
from app.models.message import Message


router = APIRouter(
    prefix="/messages",
    tags=["Student Messages"],
)


# --------------------------------------------------
# Response serialization
# --------------------------------------------------

def serialize_message(message: Message) -> dict:
    return {
        "id": message.id,
        "conversation_id": message.conversation_id,
        "role": message.role,
        "content": message.content,
        "retrieved_chunks": message.retrieved_chunks,
        "citations": message.citations,
        "created_at": message.created_at,
    }


# --------------------------------------------------
# Get messages belonging to a conversation
# --------------------------------------------------

@router.get("/conversation/{conversation_id}")
def get_conversation_messages(
    conversation_id: UUID,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    # Verify conversation ownership.
    conversation = db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    ).scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    # Count all messages in this conversation.
    total = db.scalar(
        select(func.count()).select_from(Message).where(
            Message.conversation_id == conversation_id
        )
    )

    # Retrieve messages in chronological order.
    messages = db.execute(
        select(Message)
        .where(
            Message.conversation_id == conversation_id
        )
        .order_by(
            Message.created_at.asc(),
            Message.id.asc(),
        )
        .offset(skip)
        .limit(limit)
    ).scalars().all()

    return {
        "conversation_id": str(conversation_id),
        "total": total or 0,
        "skip": skip,
        "limit": limit,
        "messages": [
            serialize_message(message)
            for message in messages
        ],
    }


