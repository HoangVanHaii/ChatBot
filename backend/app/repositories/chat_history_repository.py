"""Chat History Repository Implementation"""

from typing import List, Optional
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat_history import ChatHistory
from app.models.enums import SenderType
from app.repositories.base import BaseRepository


class ChatHistoryRepository(BaseRepository[ChatHistory]):
    """Repository quản lý bảng chat_history."""

    def __init__(self, session: AsyncSession):
        super().__init__(ChatHistory, session)

    async def get_messages_by_conversation(
        self,
        conversation_id: uuid.UUID,
        limit: int = 100,
    ) -> List[ChatHistory]:
        """Lấy toàn bộ tin nhắn của một cuộc hội thoại theo thứ tự thời gian tăng dần."""
        stmt = (
            select(ChatHistory)
            .where(ChatHistory.conversation_id == conversation_id)
            .order_by(ChatHistory.created_at.asc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_recent_messages(
        self,
        conversation_id: uuid.UUID,
        limit: int = 6,
    ) -> List[ChatHistory]:
        """Lấy các tin nhắn gần nhất phục vụ làm Context cho RAG."""
        stmt = (
            select(ChatHistory)
            .where(ChatHistory.conversation_id == conversation_id)
            .order_by(ChatHistory.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        messages = list(result.scalars().all())
        messages.reverse()  # Đảo lại theo thứ tự thời gian tăng dần
        return messages

    async def add_message(
        self,
        conversation_id: uuid.UUID,
        sender_type: SenderType,
        message: str,
        is_fallback: bool = False,
    ) -> ChatHistory:
        """Thêm một tin nhắn mới vào cuộc hội thoại."""
        chat_msg = ChatHistory(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            sender_type=sender_type,
            message=message.strip(),
            is_fallback=is_fallback,
        )
        return await self.create(chat_msg)

