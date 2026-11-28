"""Models Package Initialization

Exports all SQLAlchemy models and enums for discovery by Alembic and Service layers.
"""

from app.db.base import Base, TimestampMixin
from app.models.enums import (
    UserRole,
    DocumentSourceType,
    DocumentProcessingStatus,
    ConversationStatus,
    SenderType,
    TicketStatus,
)
from app.models.user import User
from app.models.document import Document
from app.models.chunk import DocumentChunk
from app.models.conversation import Conversation
from app.models.chat_history import ChatHistory
from app.models.support_ticket import SupportTicket
from app.models.system_setting import SystemSetting

__all__ = [
    "Base",
    "TimestampMixin",
    "UserRole",
    "DocumentSourceType",
    "DocumentProcessingStatus",
    "ConversationStatus",
    "SenderType",
    "TicketStatus",
    "User",
    "Document",
    "DocumentChunk",
    "Conversation",
    "ChatHistory",
    "SupportTicket",
    "SystemSetting",
]

