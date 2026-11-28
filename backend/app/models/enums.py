"""Database Enums Definition Module"""

import enum


class UserRole(str, enum.Enum):
    """Vai trò của người dùng trong hệ thống."""
    ADMIN = "ADMIN"
    CUSTOMER = "CUSTOMER"
    SUPPORT_STAFF = "SUPPORT_STAFF"


class DocumentSourceType(str, enum.Enum):
    """Nguồn gốc của tài liệu Knowledge Base."""
    UPLOAD = "UPLOAD"
    WEB = "WEB"


class DocumentProcessingStatus(str, enum.Enum):
    """Trạng thái vòng đời xử lý tài liệu."""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    DELETING = "DELETING"


class ConversationStatus(str, enum.Enum):
    """Trạng thái của cuộc hội thoại giữa Customer và hệ thống."""
    ACTIVE = "ACTIVE"
    WAITING = "WAITING"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class SenderType(str, enum.Enum):
    """Người gửi tin nhắn trong hội thoại."""
    CUSTOMER = "CUSTOMER"
    AI = "AI"
    STAFF = "STAFF"


class TicketStatus(str, enum.Enum):
    """Trạng thái của Support Ticket khi chuyển tiếp nhân viên."""
    WAITING = "WAITING"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"

