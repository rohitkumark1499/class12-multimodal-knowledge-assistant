
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentUploadResponse(BaseModel):
    message: str

    document_id: uuid.UUID
    version_id: uuid.UUID
    ingestion_job_id: uuid.UUID

    title: str
    file_name: str
    file_size: int

    status: str
    ingestion_status: str

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
