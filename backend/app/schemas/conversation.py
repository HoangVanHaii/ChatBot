"""Conversation and Chat History Pydantic Schemas"""

from datetime import datetime
from typing import List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ConversationStatus, SenderType


class MessageResponse(BaseModel):
    """Schema thông tin một tin nhắn trong lịch sử chat."""
    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_type: SenderType
    message: str
    is_fallback: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConversationCreate(BaseModel):
    """Schema khởi tạo cuộc hội thoại mới."""
    title: Optional[str] = Field(default="Cuộc hội thoại mới", max_length=255)


class ConversationUpdate(BaseModel):
    """Schema cập nhật trạng thái hoặc tiêu đề hội thoại."""
    title: Optional[str] = Field(default=None, max_length=255)
    status: Optional[ConversationStatus] = None


class ConversationResponse(BaseModel):
    """Schema thông tin cuộc hội thoại."""
    id: uuid.UUID
    customer_id: uuid.UUID
    title: str
    status: ConversationStatus
    created_at: datetime
    updated_at: datetime
    messages_count: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)

