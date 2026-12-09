"""Support Ticket Pydantic Schemas"""

from datetime import datetime
from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TicketStatus


class TicketCreate(BaseModel):
    """Schema tạo yêu cầu hỗ trợ mới (Manual hoặc Fallback)."""
    conversation_id: uuid.UUID
    subject: str = Field(..., min_length=2, max_length=255)
    description: str = Field(..., min_length=2)


class TicketReplyRequest(BaseModel):
    """Schema nhân viên CSKH phản hồi khách hàng."""
    message: str = Field(..., min_length=1, description="Nội dung phản hồi của nhân viên CSKH")


class TicketStatusUpdate(BaseModel):
    """Schema cập nhật trạng thái Ticket."""
    status: TicketStatus


class TicketResponse(BaseModel):
    """Schema chi tiết Support Ticket."""
    id: uuid.UUID
    conversation_id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: Optional[str] = None
    assigned_staff_id: Optional[uuid.UUID] = None
    subject: str
    description: str
    status: TicketStatus
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

