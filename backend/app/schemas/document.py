import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import DocumentStatus


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    original_filename: str
    size_bytes: int
    page_count: int
    status: DocumentStatus
    progress: int
    error_message: str | None = None
    uploaded_by: uuid.UUID | None = None
    created_at: datetime
    processed_at: datetime | None = None


class DocumentUpdate(BaseModel):
    title: str


class LibraryDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    original_filename: str
    page_count: int
    created_at: datetime


class AdminStats(BaseModel):
    users_total: int
    users_active: int
    documents_total: int
    documents_ready: int
    documents_processing: int
    documents_failed: int
    chunks_total: int
    conversations_total: int
    messages_total: int
    storage_bytes: int
