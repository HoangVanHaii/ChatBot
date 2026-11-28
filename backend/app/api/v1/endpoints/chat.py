"""Chat API Endpoint with RAG and Fallback Escalation"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_authenticated
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.conversation_service import ConversationService

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post(
    "",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Gửi câu hỏi tới AI Customer Support Agent",
)
async def chat_with_agent(
    request: ChatRequest,
    current_user: User = Depends(require_authenticated),
    session: AsyncSession = Depends(get_db),
) -> ChatResponse:
    """Khách hàng gửi câu hỏi: RAG truy xuất ngữ cảnh, Gemini sinh câu trả lời,

    và tự động kích hoạt Support Ticket nếu không đủ thông tin (is_fallback = true).
    """
    conv_service = ConversationService(session)
    return await conv_service.process_chat(
        customer_id=current_user.id,
        user_message=request.message,
        conversation_id=request.conversation_id,
        current_user=current_user,
    )

