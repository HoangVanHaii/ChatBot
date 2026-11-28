"""Document Pydantic Schemas"""

from datetime import datetime
from typing import List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.models.enums import DocumentSourceType, DocumentProcessingStatus


class DocumentBase(BaseModel):
    """Thuộc tính cơ bản của Document."""
    category: Optional[str] = Field(default=None, description="Danh mục tài liệu (FAQ, Policy, Guide,...)")
    content_summary: Optional[str] = Field(default=None, description="Tóm tắt ngắn nội dung")


class DocumentUploadResponse(BaseModel):
    """Schema trả về ngay sau khi tiếp nhận file upload."""
    document_id: uuid.UUID
    filename: str
    file_type: str
    file_size: int
    processing_status: DocumentProcessingStatus
    message: str = "Tài liệu đã được tiếp nhận và đang được xử lý trong nền."

    model_config = ConfigDict(from_attributes=True)


class DocumentStatusResponse(BaseModel):
    """Schema tra cứu tiến độ xử lý tài liệu."""
    document_id: uuid.UUID
    processing_status: DocumentProcessingStatus
    error_message: Optional[str] = None
    chunks_count: int = 0
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentResponse(DocumentBase):
    """Schema chi tiết của tài liệu Knowledge Base."""
    id: uuid.UUID
    filename: str
    original_filename: str
    object_key: str
    bucket_name: str
    file_type: str
    file_size: int
    file_hash: str
    source_type: DocumentSourceType
    source_url: Optional[str] = None
    processing_status: DocumentProcessingStatus
    error_message: Optional[str] = None
    uploaded_by: Optional[uuid.UUID] = None
    upload_date: datetime
    updated_at: datetime
    chunks_count: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)


class DocumentUpdate(BaseModel):
    """Schema cập nhật metadata tài liệu."""
    category: Optional[str] = None
    content_summary: Optional[str] = None


class WebScrapeRequest(BaseModel):
    """Schema yêu cầu thu thập dữ liệu FAQ từ đường dẫn website."""
    url: str = Field(..., description="Đường dẫn website chứa FAQ cần cào dữ liệu")
    category: Optional[str] = Field(default="FAQ Web", description="Danh mục phân loại")

