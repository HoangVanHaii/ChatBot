"""Support Ticket Repository Implementation"""

from datetime import datetime, timezone
from typing import List, Optional
import uuid
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import TicketStatus
from app.models.support_ticket import SupportTicket
from app.repositories.base import BaseRepository


class TicketRepository(BaseRepository[SupportTicket]):
    """Repository quản lý bảng support_tickets."""

    def __init__(self, session: AsyncSession):
        super().__init__(SupportTicket, session)

    async def get_by_id(self, id: uuid.UUID) -> Optional[SupportTicket]:
        """Lấy chi tiết Ticket kèm thông tin Customer và Assigned Staff."""
        stmt = (
            select(SupportTicket)
            .options(
                selectinload(SupportTicket.customer),
                selectinload(SupportTicket.assigned_staff),
            )
            .where(SupportTicket.id == id)
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def create(self, instance: SupportTicket) -> SupportTicket:
        """Tạo mới Ticket và nạp sẵn quan hệ customer/assigned_staff."""
        self.session.add(instance)
        await self.session.flush()
        loaded = await self.get_by_id(instance.id)
        return loaded or instance

    async def get_active_ticket_by_conversation(
        self, conversation_id: uuid.UUID
    ) -> Optional[SupportTicket]:
        """Kiểm tra xem hội thoại đã có Ticket đang chờ hoặc đang xử lý chưa để tránh tạo trùng lặp."""
        stmt = (
            select(SupportTicket)
            .where(SupportTicket.conversation_id == conversation_id)
            .where(SupportTicket.status.in_([TicketStatus.WAITING, TicketStatus.IN_PROGRESS]))
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def list_tickets(
        self,
        skip: int = 0,
        limit: int = 50,
        status: Optional[TicketStatus] = None,
        assigned_staff_id: Optional[uuid.UUID] = None,
        customer_id: Optional[uuid.UUID] = None,
    ) -> List[SupportTicket]:
        """Lọc và phân trang danh sách Support Tickets."""
        stmt = select(SupportTicket).options(
            selectinload(SupportTicket.customer),
            selectinload(SupportTicket.assigned_staff),
        )

        if status:
            stmt = stmt.where(SupportTicket.status == status)
        if assigned_staff_id:
            stmt = stmt.where(SupportTicket.assigned_staff_id == assigned_staff_id)
        if customer_id:
            stmt = stmt.where(SupportTicket.customer_id == customer_id)

        stmt = stmt.order_by(SupportTicket.created_at.desc()).offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def assign_ticket(
        self, ticket_id: uuid.UUID, staff_id: uuid.UUID
    ) -> Optional[SupportTicket]:
        """Gán nhân viên hỗ trợ cho ticket và chuyển trạng thái sang IN_PROGRESS."""
        ticket = await self.get_by_id(ticket_id)
        if not ticket:
            return None
        ticket.assigned_staff_id = staff_id
        if ticket.status == TicketStatus.WAITING:
            ticket.status = TicketStatus.IN_PROGRESS
        await self.session.flush()
        await self.session.refresh(ticket)
        return await self.get_by_id(ticket.id) or ticket

    async def update_ticket_status(
        self, ticket_id: uuid.UUID, status: TicketStatus
    ) -> Optional[SupportTicket]:
        """Cập nhật trạng thái ticket và tự động gán resolved_at khi hoàn tất."""
        ticket = await self.get_by_id(ticket_id)
        if not ticket:
            return None
        ticket.status = status
        if status == TicketStatus.RESOLVED:
            ticket.resolved_at = datetime.now(timezone.utc)
        await self.session.flush()
        await self.session.refresh(ticket)
        return await self.get_by_id(ticket.id) or ticket

