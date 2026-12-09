"""Support Ticket Management Service

Handles ticket assignment, staff replies (saving into chat_history), and status progression.
"""

from datetime import datetime, timezone
import logging
from typing import List, Optional
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthorizationException, NotFoundException, ValidationException
from app.core.websocket_manager import ws_manager
from app.models.enums import ConversationStatus, SenderType, TicketStatus, UserRole
from app.models.support_ticket import SupportTicket
from app.models.user import User
from app.repositories.chat_history_repository import ChatHistoryRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.ticket_repository import TicketRepository
from app.schemas.support import TicketCreate

logger = logging.getLogger(__name__)


class SupportService:
    """Service xử lý các tác vụ chăm sóc khách hàng và chuyển tiếp nhân viên (Human Handoff)."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.ticket_repo = TicketRepository(session)
        self.chat_repo = ChatHistoryRepository(session)
        self.conv_repo = ConversationRepository(session)

    async def list_tickets(
        self,
        current_user: User,
        skip: int = 0,
        limit: int = 50,
        status: Optional[TicketStatus] = None,
    ) -> List[SupportTicket]:
        """Lấy danh sách tickets có phân quyền."""
        if current_user.role == UserRole.CUSTOMER:
            return await self.ticket_repo.list_tickets(
                skip=skip, limit=limit, status=status, customer_id=current_user.id
            )
        # ADMIN và SUPPORT_STAFF được xem tất cả
        return await self.ticket_repo.list_tickets(skip=skip, limit=limit, status=status)

    async def get_ticket(self, ticket_id: uuid.UUID, current_user: User) -> SupportTicket:
        """Lấy chi tiết một ticket và kiểm tra quyền truy cập."""
        ticket = await self.ticket_repo.get_by_id(ticket_id)
        if not ticket:
            raise NotFoundException(f"Không tìm thấy Ticket ID: {ticket_id}")

        if current_user.role == UserRole.CUSTOMER and ticket.customer_id != current_user.id:
            raise AuthorizationException("Bạn không có quyền truy cập vào yêu cầu hỗ trợ này.")

        return ticket

    async def create_manual_ticket(
        self, data: TicketCreate, customer: User
    ) -> SupportTicket:
        """Khách hàng chủ động nhấn nút yêu cầu nhân viên hỗ trợ."""
        conv = await self.conv_repo.get_by_id(data.conversation_id)
        if not conv or conv.customer_id != customer.id:
            raise NotFoundException("Cuộc hội thoại không tồn tại hoặc không thuộc quyền sở hữu của bạn.")

        # Kiểm tra tránh tạo trùng lặp
        active = await self.ticket_repo.get_active_ticket_by_conversation(data.conversation_id)
        if active:
            raise ValidationException("Cuộc hội thoại này đã có một yêu cầu hỗ trợ đang chờ xử lý.")

        ticket = SupportTicket(
            id=uuid.uuid4(),
            conversation_id=data.conversation_id,
            customer_id=customer.id,
            subject=data.subject,
            description=data.description,
            status=TicketStatus.WAITING,
        )
        created = await self.ticket_repo.create(ticket)
        await self.conv_repo.update_status(data.conversation_id, ConversationStatus.WAITING)

        # Phát thông báo WebSocket tới toàn bộ nhân viên CSKH
        try:
            await ws_manager.broadcast_to_staff({
                "event": "new_ticket",
                "ticket_id": str(created.id),
                "conversation_id": str(created.conversation_id),
                "customer_name": customer.full_name,
                "subject": created.subject,
                "description": created.description,
                "status": "WAITING",
                "source": "CUSTOMER_MANUAL",
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
            await ws_manager.broadcast_to_conversation(
                str(created.conversation_id),
                {
                    "event": "ticket_created",
                    "ticket_id": str(created.id),
                    "status": "WAITING",
                }
            )
        except Exception as ws_err:
            logger.warning(f"Lỗi emit WebSocket khi tạo manual ticket: {ws_err}")

        return created

    async def assign_ticket_to_staff(
        self, ticket_id: uuid.UUID, staff: User
    ) -> SupportTicket:
        """Nhân viên CSKH nhận xử lý ticket và trực tiếp tham gia hội thoại với khách hàng."""
        ticket = await self.get_ticket(ticket_id, staff)
        assigned = await self.ticket_repo.assign_ticket(ticket.id, staff.id)
        # Chuyển trạng thái conversation sang IN_PROGRESS
        await self.conv_repo.update_status(ticket.conversation_id, ConversationStatus.IN_PROGRESS)

        # Thêm tin nhắn chào của nhân viên vào cuộc trò chuyện
        greeting = f"👋 Xin chào Anh/Chị! Em là {staff.full_name} thuộc bộ phận CSKH đã tham gia cuộc hội thoại. Em có thể hỗ trợ gì cho mình ạ?"
        await self.chat_repo.add_message(
            conversation_id=ticket.conversation_id,
            sender_type=SenderType.STAFF,
            message=greeting,
            is_fallback=False,
        )

        try:
            await ws_manager.broadcast_to_staff({
                "event": "ticket_assigned",
                "ticket_id": str(ticket.id),
                "assigned_staff_id": str(staff.id),
                "assigned_staff_name": staff.full_name,
                "status": "IN_PROGRESS",
            })
            await ws_manager.broadcast_to_conversation(
                str(ticket.conversation_id),
                {
                    "event": "staff_joined",
                    "assigned_staff_name": staff.full_name,
                    "message": greeting,
                    "status": "IN_PROGRESS",
                }
            )
        except Exception as ws_err:
            logger.warning(f"Lỗi emit WebSocket khi assign ticket: {ws_err}")

        return assigned

    async def reply_to_customer(
        self, ticket_id: uuid.UUID, staff: User, reply_message: str
    ) -> SupportTicket:
        """Nhân viên CSKH trả lời khách hàng.

        Tin nhắn được ghi nhận vào chat_history với sender_type = STAFF.
        """
        ticket = await self.get_ticket(ticket_id, staff)

        # 1. Lưu tin nhắn nhân viên vào chat_history
        await self.chat_repo.add_message(
            conversation_id=ticket.conversation_id,
            sender_type=SenderType.STAFF,
            message=reply_message,
            is_fallback=False,
        )

        # 2. Cập nhật assigned staff nếu chưa gán
        if not ticket.assigned_staff_id:
            ticket.assigned_staff_id = staff.id

        # 3. Chuyển trạng thái ticket và conversation sang IN_PROGRESS
        ticket.status = TicketStatus.IN_PROGRESS
        await self.conv_repo.update_status(ticket.conversation_id, ConversationStatus.IN_PROGRESS)
        await self.session.flush()
        ticket = await self.ticket_repo.get_by_id(ticket.id) or ticket

        # 4. Phát tin nhắn qua WebSocket tới khách hàng theo thời gian thực
        try:
            await ws_manager.broadcast_to_conversation(
                str(ticket.conversation_id),
                {
                    "event": "staff_reply",
                    "conversation_id": str(ticket.conversation_id),
                    "ticket_id": str(ticket.id),
                    "sender_type": "STAFF",
                    "sender_name": staff.full_name,
                    "message": reply_message,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            await ws_manager.broadcast_to_staff(
                {
                    "event": "ticket_updated",
                    "ticket_id": str(ticket.id),
                    "status": "IN_PROGRESS",
                    "last_reply_by": staff.full_name,
                }
            )
        except Exception as ws_err:
            logger.warning(f"Lỗi broadcast WebSocket khi nhân viên trả lời ticket {ticket.id}: {ws_err}")

        return ticket

    async def update_status(
        self, ticket_id: uuid.UUID, new_status: TicketStatus, user: User
    ) -> SupportTicket:
        """Cập nhật trạng thái ticket (WAITING -> IN_PROGRESS -> RESOLVED)."""
        ticket = await self.get_ticket(ticket_id, user)
        if user.role == UserRole.CUSTOMER and new_status != TicketStatus.RESOLVED:
            raise AuthorizationException("Khách hàng chỉ có thể kết thúc phiên hỗ trợ.")

        updated = await self.ticket_repo.update_ticket_status(ticket.id, new_status)
        if new_status == TicketStatus.RESOLVED:
            # Chuyển trạng thái conversation về ACTIVE để khách hàng tiếp tục chat với Bot AI
            await self.conv_repo.update_status(ticket.conversation_id, ConversationStatus.ACTIVE)
            farewell = "🔔 Phiên hỗ trợ trực tiếp với Nhân viên đã kết thúc. Trợ lý AI sẵn sàng tiếp tục hỗ trợ Anh/Chị!"
            await self.chat_repo.add_message(
                conversation_id=ticket.conversation_id,
                sender_type=SenderType.AI,
                message=farewell,
                is_fallback=False,
            )

        try:
            await ws_manager.broadcast_to_staff({
                "event": "ticket_status_updated",
                "ticket_id": str(ticket.id),
                "status": new_status.value,
            })
            await ws_manager.broadcast_to_conversation(
                str(ticket.conversation_id),
                {
                    "event": "session_ended",
                    "status": new_status.value,
                    "conversation_status": "ACTIVE" if new_status == TicketStatus.RESOLVED else "IN_PROGRESS",
                }
            )
        except Exception as ws_err:
            logger.warning(f"Lỗi emit WebSocket khi update status: {ws_err}")

        return updated

