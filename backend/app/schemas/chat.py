"""Chat Pydantic Schemas"""

from datetime import datetime
from typing import List, Optional
import uuid
from pydantic import BaseModel, Field


class SourceCitationSchema(BaseModel):
    """Schema nguồn tài liệu trích dẫn đi kèm câu trả lời."""
    document_id: Optional[str] = None
    filename: str
    chunk_index: int
    content_excerpt: str
    similarity_score: float


class ChatRequest(BaseModel):
    """Yêu cầu gửi câu hỏi tới AI Agent."""
    conversation_id: Optional[uuid.UUID] = Field(
        default=None,
        description="ID cuộc hội thoại (nếu để trống, hệ thống sẽ tự khởi tạo cuộc hội thoại mới)",
    )
    message: str = Field(..., min_length=1, max_length=2000, description="Nội dung câu hỏi của khách hàng")


class ChatResponse(BaseModel):
    """Phản hồi từ AI Agent kèm nguồn trích dẫn và cờ Fallback."""
    conversation_id: uuid.UUID
    user_message: str
    answer: str
    is_fallback: bool
    confidence_score: float
    fallback_reason: Optional[str] = None
    sources: List[SourceCitationSchema] = []
    created_at: datetime

