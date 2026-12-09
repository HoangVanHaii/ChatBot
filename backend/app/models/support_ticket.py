"""Support Ticket Model Definition"""

import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Text, DateTime, ForeignKey, Enum as SQLEnum, inspect as sa_inspect
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import TicketStatus


class SupportTicket(Base, TimestampMixin):
    """Bảng lưu trữ yêu cầu hỗ trợ chuyển tiếp từ AI sang nhân viên chăm sóc khách hàng (Human Handoff)."""
    __tablename__ = "support_tickets"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assigned_staff_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[TicketStatus] = mapped_column(
        SQLEnum(TicketStatus, name="ticket_status_enum", native_enum=False),
        default=TicketStatus.WAITING,
        nullable=False,
        index=True,
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    conversation = relationship("Conversation", back_populates="tickets")
    customer = relationship("User", foreign_keys=[customer_id], back_populates="customer_tickets")
    assigned_staff = relationship("User", foreign_keys=[assigned_staff_id], back_populates="assigned_tickets")

    @property
    def customer_name(self) -> Optional[str]:
        """Trả về họ tên khách hàng an toàn nếu quan hệ customer đã được nạp."""
        state = sa_inspect(self)
        if "customer" not in state.unloaded and self.customer is not None:
            return self.customer.full_name
        return None

    def __repr__(self) -> str:
        return f"<SupportTicket(id={self.id}, status='{self.status}', customer_id={self.customer_id})>"

