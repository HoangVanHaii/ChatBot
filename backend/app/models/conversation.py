"""Conversation Model Definition"""

import uuid
from typing import List
from sqlalchemy import String, Enum as SQLEnum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import ConversationStatus


class Conversation(Base, TimestampMixin):
    """Bảng cuộc hội thoại giữa Customer và hệ thống hỗ trợ."""
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), default="Cuộc hội thoại mới", nullable=False)
    status: Mapped[ConversationStatus] = mapped_column(
        SQLEnum(ConversationStatus, name="conversation_status_enum", native_enum=False),
        default=ConversationStatus.ACTIVE,
        nullable=False,
        index=True,
    )

    # Relationships
    customer = relationship("User", back_populates="conversations")
    messages = relationship(
        "ChatHistory",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ChatHistory.created_at",
    )
    tickets = relationship(
        "SupportTicket",
        back_populates="conversation",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, title='{self.title}', status='{self.status}')>"

