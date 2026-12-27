
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_student
from app.db.database import get_db
from app.models.user import User
from app.models.conversation import Conversation



router = APIRouter(
    prefix="/conversations",
    tags=["Student Conversations"],
)


# --------------------------------------------------
# Request schemas
# --------------------------------------------------

class ConversationUpdateRequest(BaseModel):
    title: str | None = Field(
        default=None,
        max_length=255,
    )

    is_active: bool | None = None


# --------------------------------------------------
# Response serialization
# --------------------------------------------------

def serialize_conversation(conversation: Conversation) -> dict:
    return {
        "id": conversation.id,
        "user_id": conversation.user_id,
        "title": conversation.title,
        "is_active": conversation.is_active,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
    }


# --------------------------------------------------
# Get logged-in student's conversations
# --------------------------------------------------

@router.get("/")
def get_my_conversations(
    is_active: bool | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    query = select(Conversation).where(
        Conversation.user_id == current_user.id
    )

    if is_active is not None:
        query = query.where(
            Conversation.is_active == is_active
        )

    # Get total matching conversations before pagination.
    total = db.scalar(
        select(func.count()).select_from(
            query.subquery()
        )
    )

    # Retrieve paginated conversations.
    conversations = db.execute(
        query
        .order_by(
            Conversation.updated_at.desc(),
            Conversation.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    ).scalars().all()

    return {
        "total": total or 0,
        "skip": skip,
        "limit": limit,
        "conversations": [
            serialize_conversation(conversation)
            for conversation in conversations
        ],
    }


# --------------------------------------------------
# Get one conversation
# --------------------------------------------------

@router.get("/{conversation_id}")
def get_my_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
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

    return serialize_conversation(conversation)


# --------------------------------------------------
# Update conversation title / active status
# --------------------------------------------------

@router.patch("/{conversation_id}")
def update_my_conversation(
    conversation_id: UUID,
    request: ConversationUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    update_data = request.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one field must be provided.",
        )

    if "title" in update_data:
        title = update_data["title"]

        if title is not None:
            title = title.strip()

            if not title:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Conversation title cannot be empty.",
                )

            update_data["title"] = title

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

    for field, value in update_data.items():
        setattr(conversation, field, value)

    conversation.updated_at = datetime.now(timezone.utc)

    try:
        db.commit()
        db.refresh(conversation)
    except Exception:
        db.rollback()
        raise

    return serialize_conversation(conversation)


# --------------------------------------------------
# Delete conversation
# --------------------------------------------------

@router.delete("/{conversation_id}")
def delete_my_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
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

    try:
        db.delete(conversation)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "message": "Conversation deleted successfully.",
        "conversation_id": str(conversation_id),
    }
