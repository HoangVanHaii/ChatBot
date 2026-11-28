"""Conversation Management API Endpoints"""

from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_authenticated
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
    MessageResponse,
)
from app.services.conversation_service import ConversationService

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.get(
    "",
    response_model=List[ConversationResponse],
    status_code=status.HTTP_200_OK,
    summary="Danh sách cuộc hội thoại",
)
async def list_conversations(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_authenticated),
    session: AsyncSession = Depends(get_db),
) -> List[ConversationResponse]:
    """Lấy danh sách các cuộc hội thoại (Customer chỉ thấy của mình, Staff/Admin thấy tất cả)."""
    conv_service = ConversationService(session)
    convs = await conv_service.list_conversations(current_user=current_user, skip=skip, limit=limit)
    res = []
    for c in convs:
        resp = ConversationResponse.model_validate(c)
        resp.messages_count = len(c.messages) if c.messages else 0
        res.append(resp)
    return res


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Khởi tạo cuộc hội thoại mới",
)
async def create_conversation(
    data: Optional[ConversationCreate] = None,
    current_user: User = Depends(require_authenticated),
    session: AsyncSession = Depends(get_db),
) -> ConversationResponse:
    """Tạo một phiên hội thoại mới cho khách hàng."""
    conv_service = ConversationService(session)
    conv = await conv_service.create_conversation(customer_id=current_user.id, data=data)
    resp = ConversationResponse.model_validate(conv)
    resp.messages_count = 0
    return resp


@router.get(
    "/{conversation_id}",
    response_model=ConversationResponse,
    status_code=status.HTTP_200_OK,
    summary="Chi tiết cuộc hội thoại",
)
async def get_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(require_authenticated),
    session: AsyncSession = Depends(get_db),
) -> ConversationResponse:
    """Xem thông tin chi tiết một cuộc hội thoại."""
    conv_service = ConversationService(session)
    conv = await conv_service.get_conversation(conversation_id, current_user)
    resp = ConversationResponse.model_validate(conv)
    resp.messages_count = len(conv.messages) if conv.messages else 0
    return resp


@router.get(
    "/{conversation_id}/messages",
    response_model=List[MessageResponse],
    status_code=status.HTTP_200_OK,
    summary="Lịch sử tin nhắn trong cuộc hội thoại",
)
async def get_conversation_messages(
    conversation_id: uuid.UUID,
    current_user: User = Depends(require_authenticated),
    session: AsyncSession = Depends(get_db),
) -> List[MessageResponse]:
    """Lấy toàn bộ lịch sử tin nhắn giữa Customer, AI và Support Staff."""
    conv_service = ConversationService(session)
    messages = await conv_service.get_messages(conversation_id, current_user)
    return [MessageResponse.model_validate(m) for m in messages]


@router.patch(
    "/{conversation_id}",
    response_model=ConversationResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật tiêu đề hoặc trạng thái hội thoại",
)
async def update_conversation(
    conversation_id: uuid.UUID,
    update_data: ConversationUpdate,
    current_user: User = Depends(require_authenticated),
    session: AsyncSession = Depends(get_db),
) -> ConversationResponse:
    """Cập nhật tiêu đề hoặc chuyển trạng thái cuộc hội thoại."""
    conv_service = ConversationService(session)
    updated = await conv_service.update_conversation(conversation_id, update_data, current_user)
    resp = ConversationResponse.model_validate(updated)
    resp.messages_count = len(updated.messages) if updated.messages else 0
    return resp

