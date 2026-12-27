
from fastapi import FastAPI

from app.api.v1.auth import router as auth_router

from fastapi import Depends
from app.core.dependencies import (
    get_current_user,
    get_current_admin,
    get_current_student,
)
from app.models.user import User
from app.api.v1.documents import router as documents_router
from app.api.v1.questions import router as questions_router
from app.api.v1.assets import router as assets_router
from app.api.v1.conversations import router as conversations_router
from app.api.v1.messages import router as messages_router

app = FastAPI(
    title="Class 12 Multimodal Knowledge Assistant",
    description="AI-powered knowledge assistant for Class 12 students.",
    version="1.0.0",
)

app.include_router(
    auth_router,
    prefix="/api/v1",
)

app.include_router(
    documents_router,
    prefix="/api/v1",
)

app.include_router(
    questions_router,
    prefix="/api/v1",
)

app.include_router(
    assets_router,
    prefix="/api/v1",
)

app.include_router(
    conversations_router,
    prefix="/api/v1",
)

app.include_router(
    messages_router,
    prefix="/api/v1",
)

@app.get("/", tags=["Health"])
def root():
    return {
        "message": "Class 12 Multimodal Knowledge Assistant API is running."
    }


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy"
    }

@app.get("/api/v1/test/me", tags=["Authentication Tests"])
def read_current_user(
    current_user: User = Depends(get_current_user),
):
    return {
        "email": current_user.email,
        "role": current_user.role.name,
    }


@app.get("/api/v1/test/admin", tags=["Authentication Tests"])
def admin_test(
    current_user: User = Depends(get_current_admin),
):
    return {"message": "Admin access granted"}


@app.get("/api/v1/test/student", tags=["Authentication Tests"])
def student_test(
    current_user: User = Depends(get_current_student),
):
    return {"message": "Student access granted"}