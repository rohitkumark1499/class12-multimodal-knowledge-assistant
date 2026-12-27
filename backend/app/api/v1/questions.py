
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_student
from app.core.config import settings
from app.db.database import get_db
from app.models.user import User
from app.services.answer_service import answer_student_question


router = APIRouter(
    prefix="/questions",
    tags=["Student Questions"],
)


class QuestionRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=5000,
    )

    conversation_id: UUID | None = None


@router.post("/ask")
def ask_question(
    request: QuestionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    return answer_student_question(
        db=db,
        question=request.question.strip(),
        current_user_id=current_user.id,
        conversation_id=request.conversation_id,
        top_k=settings.retrieval_top_k,
    )
