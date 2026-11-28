"""Conversation Repository Implementation"""

from typing import List, Optional
import uuid
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.enums import ConversationStatus
from app.repositories.base import BaseRepository


class ConversationRepository(BaseRepository[Conversation]):
    """Repository quản lý bảng conversations."""

    def __init__(self, session: AsyncSession):
        super().__init__(Conversation, session)

    async def list_by_customer(
        self,
        customer_id: uuid.UUID,
        skip: int = 0,
        limit: int = 50,
        status: Optional[ConversationStatus] = None,
    ) -> List[Conversation]:
        """Lấy danh sách hội thoại của một khách hàng cụ thể."""
        stmt = (
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.customer_id == customer_id)
        )
        if status:
            stmt = stmt.where(Conversation.status == status)

        stmt = stmt.order_by(Conversation.updated_at.desc()).offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_all_conversations(
        self,
        skip: int = 0,
        limit: int = 50,
        status: Optional[ConversationStatus] = None,
    ) -> List[Conversation]:
        """Lấy danh sách tất cả hội thoại (dành cho Admin / Staff)."""
        stmt = select(Conversation).options(selectinload(Conversation.messages))
        if status:
            stmt = stmt.where(Conversation.status == status)

        stmt = stmt.order_by(Conversation.updated_at.desc()).offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_with_messages(self, conversation_id: uuid.UUID) -> Optional[Conversation]:
        """Lấy chi tiết cuộc hội thoại kèm toàn bộ tin nhắn."""
        stmt = (
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.id == conversation_id)
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def update_status(
        self, conversation_id: uuid.UUID, status: ConversationStatus
    ) -> Optional[Conversation]:
        """Cập nhật trạng thái hội thoại."""
        conv = await self.get_by_id(conversation_id)
        if not conv:
            return None
        conv.status = status
        await self.session.flush()
        await self.session.refresh(conv)
        return conv

