
from datetime import datetime, timezone, timedelta
from typing import Any
from uuid import UUID

from fastapi.encoders import jsonable_encoder
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation
from app.models.message import Message

from app.services.retrieval_service import retrieve_relevant_chunks
from app.services.answer_generation import generate_grounded_answer
from app.services.asset_retrieval import retrieve_assets_for_citations


CONVERSATION_HISTORY_LIMIT = 10


def answer_student_question(
    db: Session,
    question: str,
    current_user_id: UUID,
    conversation_id: UUID | None = None,
    top_k: int = 5,
    subject_ids: list[str] | None = None,
) -> dict[str, Any]:
    """
    Complete question-answer workflow:

    1. Validate conversation ownership when continuing a conversation.
    2. Retrieve recent conversation history.
    3. Retrieve relevant document chunks.
    4. Generate a grounded answer using conversation history.
    5. Retrieve assets associated with citations.
    6. Save the user question and assistant answer.
    7. Return the conversation ID and answer.
    """

    # --------------------------------------------------
    # Step 1: Validate existing conversation and ownership
    # --------------------------------------------------

    conversation = None
    conversation_history = []

    if conversation_id is not None:
        conversation = db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == current_user_id,
            )
        ).scalar_one_or_none()

        if conversation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )

        # --------------------------------------------------
        # Step 2: Retrieve the latest conversation messages
        # --------------------------------------------------

        recent_messages = db.execute(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.role.in_(["user", "assistant"]),
            )
            .order_by(
                Message.created_at.desc(),
                Message.id.desc(),
            )
            .limit(CONVERSATION_HISTORY_LIMIT)
        ).scalars().all()

        # Reverse to restore chronological order.
        recent_messages.reverse()

        conversation_history = [
            {
                "role": message.role,
                "content": message.content,
            }
            for message in recent_messages
        ]

    # --------------------------------------------------
    # Step 3: Retrieve relevant document chunks
    # --------------------------------------------------

    retrieved_chunks = retrieve_relevant_chunks(
        db=db,
        query=question,
        top_k=top_k,
        subject_ids=subject_ids,
    )

    # --------------------------------------------------
    # Step 4: Generate grounded answer with conversation history
    # --------------------------------------------------

    answer_result = generate_grounded_answer(
        question=question,
        retrieved_chunks=retrieved_chunks,
        conversation_history=conversation_history,
    )

    citations = answer_result["citations"]

    # --------------------------------------------------
    # Step 5: Retrieve images associated with citations
    # --------------------------------------------------

    images = []

    if answer_result["answerable"] and citations:
        images = retrieve_assets_for_citations(
            db=db,
            citations=citations,
        )

    # --------------------------------------------------
    # Step 6: Create a new conversation if necessary
    # --------------------------------------------------

    if conversation is None:
        conversation = Conversation(
            user_id=current_user_id,
            title=question.strip()[:255],
            is_active=True,
        )

        db.add(conversation)
        db.flush()

    # --------------------------------------------------
    # Step 7: Save user question
    # --------------------------------------------------

    message_timestamp = datetime.now(timezone.utc)

    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=question.strip(),
        created_at=message_timestamp,
    )

    db.add(user_message)

    # --------------------------------------------------
    # Step 8: Save assistant answer
    # --------------------------------------------------

    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=answer_result["answer"],
        citations=jsonable_encoder(citations),
        created_at=message_timestamp + timedelta(microseconds=1),
    )

    db.add(assistant_message)

    # --------------------------------------------------
    # Step 9: Update conversation timestamp
    # --------------------------------------------------

    conversation.updated_at = datetime.now(timezone.utc)

    # Commit conversation and both messages together.
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    # --------------------------------------------------
    # Step 10: Return complete response
    # --------------------------------------------------

    return {
        "conversation_id": str(conversation.id),
        "answer": answer_result["answer"],
        "answerable": answer_result["answerable"],
        "citations": citations,
        "images": images,
        "provider": answer_result["provider"],
        "model": answer_result["model"],
    }
