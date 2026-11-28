"""Schemas Package Initialization"""

from app.schemas.token import Token, TokenPayload
from app.schemas.user import UserBase, UserCreate, UserUpdate, UserResponse
from app.schemas.auth import LoginRequest, RegisterRequest
from app.schemas.document import (
    DocumentBase,
    DocumentUploadResponse,
    DocumentStatusResponse,
    DocumentResponse,
    DocumentUpdate,
    WebScrapeRequest,
)
from app.schemas.chat import ChatRequest, ChatResponse, SourceCitationSchema
from app.schemas.conversation import (
    ConversationCreate,
    ConversationUpdate,
    ConversationResponse,
    MessageResponse,
)
from app.schemas.support import (
    TicketCreate,
    TicketReplyRequest,
    TicketStatusUpdate,
    TicketResponse,
)
from app.schemas.analytics import AnalyticsResponse, DailyMessageStat, StatusStat

__all__ = [
    "Token",
    "TokenPayload",
    "UserBase",
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "LoginRequest",
    "RegisterRequest",
    "DocumentBase",
    "DocumentUploadResponse",
    "DocumentStatusResponse",
    "DocumentResponse",
    "DocumentUpdate",
    "WebScrapeRequest",
    "ChatRequest",
    "ChatResponse",
    "SourceCitationSchema",
    "ConversationCreate",
    "ConversationUpdate",
    "ConversationResponse",
    "MessageResponse",
    "TicketCreate",
    "TicketReplyRequest",
    "TicketStatusUpdate",
    "TicketResponse",
    "AnalyticsResponse",
    "DailyMessageStat",
    "StatusStat",
]
