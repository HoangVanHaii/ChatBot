"""Chat API Endpoint with RAG and Fallback Escalation"""

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_authenticated
from app.db.database import AsyncSessionLocal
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


@router.post(
    "/stream",
    status_code=status.HTTP_200_OK,
    summary="Gửi câu hỏi tới AI Customer Support Agent (SSE Streaming)",
)
async def stream_chat_with_agent(
    request: ChatRequest,
    current_user: User = Depends(require_authenticated),
) -> StreamingResponse:
    """Stream câu trả lời theo từng token qua Server-Sent Events (SSE), giữ nguyên endpoint cũ."""
    user_id = current_user.id

    async def event_generator():
        async with AsyncSessionLocal() as stream_session:
            try:
                conv_service = ConversationService(stream_session)
                async for chunk in conv_service.process_chat_stream(
                    customer_id=user_id,
                    user_message=request.message,
                    conversation_id=request.conversation_id,
                    current_user=current_user,
                ):
                    if '"event": "done"' in chunk:
                        await stream_session.commit()
                    yield chunk
                await stream_session.commit()
            except Exception:
                await stream_session.rollback()
                raise

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

