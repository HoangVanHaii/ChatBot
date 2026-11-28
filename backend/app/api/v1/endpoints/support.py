"""Support Ticket API Endpoints"""

from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_authenticated, require_support_or_admin
from app.models.enums import TicketStatus
from app.models.user import User
from app.schemas.support import (
    TicketCreate,
    TicketReplyRequest,
    TicketResponse,
    TicketStatusUpdate,
)
from app.services.support_service import SupportService

router = APIRouter(prefix="/support", tags=["Support Tickets"])


@router.get(
    "/tickets",
    response_model=List[TicketResponse],
    status_code=status.HTTP_200_OK,
    summary="Danh sách yêu cầu hỗ trợ (Support Tickets)",
)
async def list_tickets(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    status_filter: Optional[TicketStatus] = Query(default=None),
    current_user: User = Depends(require_authenticated),
    session: AsyncSession = Depends(get_db),
) -> List[TicketResponse]:
    """Lấy danh sách các Support Ticket (Customer xem của mình, Staff/Admin xem tất cả)."""
    support_service = SupportService(session)
    tickets = await support_service.list_tickets(
        current_user=current_user, skip=skip, limit=limit, status=status_filter
    )
    return [TicketResponse.model_validate(t) for t in tickets]


@router.post(
    "/tickets",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Khách hàng chủ động yêu cầu nhân viên CSKH hỗ trợ",
)
async def create_manual_ticket(
    data: TicketCreate,
    current_user: User = Depends(require_authenticated),
    session: AsyncSession = Depends(get_db),
) -> TicketResponse:
    """Tạo Support Ticket khi khách hàng bấm nút 'Gặp nhân viên hỗ trợ'."""
    support_service = SupportService(session)
    ticket = await support_service.create_manual_ticket(data, current_user)
    return TicketResponse.model_validate(ticket)


@router.get(
    "/tickets/{ticket_id}",
    response_model=TicketResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem chi tiết Support Ticket",
)
async def get_ticket_detail(
    ticket_id: uuid.UUID,
    current_user: User = Depends(require_authenticated),
    session: AsyncSession = Depends(get_db),
) -> TicketResponse:
    """Lấy chi tiết yêu cầu hỗ trợ."""
    support_service = SupportService(session)
    ticket = await support_service.get_ticket(ticket_id, current_user)
    return TicketResponse.model_validate(ticket)


@router.post(
    "/tickets/{ticket_id}/assign",
    response_model=TicketResponse,
    status_code=status.HTTP_200_OK,
    summary="Nhân viên nhận xử lý Ticket (Staff/Admin)",
)
async def assign_ticket(
    ticket_id: uuid.UUID,
    staff: User = Depends(require_support_or_admin),
    session: AsyncSession = Depends(get_db),
) -> TicketResponse:
    """Nhân viên CSKH gán ticket cho chính mình và chuyển sang IN_PROGRESS."""
    support_service = SupportService(session)
    ticket = await support_service.assign_ticket_to_staff(ticket_id, staff)
    return TicketResponse.model_validate(ticket)


@router.post(
    "/tickets/{ticket_id}/reply",
    response_model=TicketResponse,
    status_code=status.HTTP_200_OK,
    summary="Nhân viên CSKH trả lời khách hàng (Staff/Admin)",
)
async def reply_ticket(
    ticket_id: uuid.UUID,
    request: TicketReplyRequest,
    staff: User = Depends(require_support_or_admin),
    session: AsyncSession = Depends(get_db),
) -> TicketResponse:
    """Nhân viên trả lời khách hàng (tin nhắn lưu vào chat_history với sender_type = STAFF)."""
    support_service = SupportService(session)
    ticket = await support_service.reply_to_customer(ticket_id, staff, request.message)
    return TicketResponse.model_validate(ticket)


@router.patch(
    "/tickets/{ticket_id}/status",
    response_model=TicketResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật trạng thái Ticket (Staff/Admin hoặc Khách hàng kết thúc hỗ trợ)",
)
async def update_ticket_status(
    ticket_id: uuid.UUID,
    request: TicketStatusUpdate,
    current_user: User = Depends(require_authenticated),
    session: AsyncSession = Depends(get_db),
) -> TicketResponse:
    """Cập nhật trạng thái Ticket (Staff/Admin có toàn quyền; Khách hàng có thể kết thúc phiên hỗ trợ)."""
    support_service = SupportService(session)
    ticket = await support_service.update_status(ticket_id, request.status, current_user)
    return TicketResponse.model_validate(ticket)

