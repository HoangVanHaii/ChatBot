"""API v1 Main Router Module

Registers all RESTful sub-routers for Authentication, Users, Documents,
Chat, Conversations, Support Tickets, and Analytics.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    users,
    documents,
    chat,
    conversations,
    support,
    analytics,
    ws,
)

api_v1_router = APIRouter(prefix="/v1")

# Đăng ký tất cả các Router thành phần
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(documents.router)
api_v1_router.include_router(chat.router)
api_v1_router.include_router(conversations.router)
api_v1_router.include_router(support.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(ws.router)
