"""Conversation and Chat Management Service

Coordinates conversation lifecycle, customer message storage, RAG orchestration,
and automated Support Ticket escalation upon Fallback / Human Handoff.
"""

from datetime import datetime, timezone
import json
import logging
import re
from typing import Any, AsyncGenerator, List, Optional
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.rag_system import RAGSystem, get_shared_rag_system
from app.core.exceptions import AuthorizationException, NotFoundException
from app.core.websocket_manager import ws_manager
from app.models.conversation import Conversation
from app.models.enums import ConversationStatus, SenderType, TicketStatus, UserRole
from app.models.support_ticket import SupportTicket
from app.models.user import User
from app.repositories.chat_history_repository import ChatHistoryRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.ticket_repository import TicketRepository
from app.repositories.user_repository import UserRepository
from app.schemas.chat import ChatResponse, SourceCitationSchema
from app.schemas.conversation import ConversationCreate, ConversationUpdate

logger = logging.getLogger(__name__)

# Các mẫu regex nhận diện ý định muốn trò chuyện trực tiếp với Nhân viên CSKH (Human Handoff)
HUMAN_HANDOFF_PATTERNS = [
    r"(gặp|gap)\s+(nhân\s*viên|nhan\s*vien|cskh|tư\s*vấn|tu\s*van|người|nguoi|hỗ\s*trợ|ho\s*tro|admin)",
    r"(chat|nhắn|nói\s*chuyện|noi\s*chuyen|trao\s*đổi)\s+(với|voi)\s+(nhân\s*viên|nhan\s*vien|cskh|tư\s*vấn|tu\s*van|người|nguoi)",
    r"(kết\s*nối|ket\s*noi|chuyển\s*sang|chuyen\s*sang|liên\s*hệ|lien\s*he)\s+(nhân\s*viên|nhan\s*vien|cskh|tư\s*vấn|tu\s*van)",
    r"^(nhân\s*viên|nhan\s*vien|cskh|tư\s*vấn\s*viên|tu\s*van\s*vien)[\s!\.\?]*$",
    r"(cho|cần|muốn)\s+(gặp|nói\s*chuyện)\s+(nhân\s*viên|cskh|người|tư\s*vấn)",
    r"^(human|agent|support\s*agent|live\s*agent|talk\s*to\s*(human|agent))[\s!\.\?]*$",
]


def is_human_handoff_intent(text: str) -> bool:
    """Tự động nhận diện ý định khách hàng muốn gặp/trò chuyện trực tiếp với Nhân viên CSKH."""
    clean = text.strip().lower()
    for pat in HUMAN_HANDOFF_PATTERNS:
        if re.search(pat, clean):
            return True
    return False


def is_too_short_or_ambiguous(text: str) -> bool:
    """Nhận diện tin nhắn quá ngắn hoặc quá mơ hồ (<= 2 từ hoặc < 8 ký tự)."""
    clean = re.sub(r"[\s!\.\?~,;:]+", " ", text.strip().lower()).strip()
    words = clean.split()
    return len(words) <= 2 or len(clean) < 8


class ConversationService:
    """Service xử lý nghiệp vụ hội thoại và tương tác chat giữa Khách hàng và AI."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.conv_repo = ConversationRepository(session)
        self.chat_repo = ChatHistoryRepository(session)
        self.ticket_repo = TicketRepository(session)
        self.user_repo = UserRepository(session)
        self._rag_system: Optional[RAGSystem] = None

    @property
    def rag_system(self) -> RAGSystem:
        """Chỉ lấy RAGSystem dùng chung khi thực sự cần xử lý AI chat."""
        if self._rag_system is None:
            self._rag_system = get_shared_rag_system()
        return self._rag_system

    def _verify_ownership(self, conversation: Conversation, current_user: User) -> None:
        """Đảm bảo khách hàng chỉ được truy cập vào cuộc hội thoại của chính mình."""
        if current_user.role == UserRole.CUSTOMER and conversation.customer_id != current_user.id:
            raise AuthorizationException("Bạn không có quyền truy cập vào cuộc hội thoại này.")

    async def create_conversation(
        self, customer_id: uuid.UUID, data: Optional[ConversationCreate] = None
    ) -> Conversation:
        """Khởi tạo cuộc hội thoại mới."""
        title = data.title if data and data.title else "Cuộc hội thoại mới"
        conv = Conversation(
            id=uuid.uuid4(),
            customer_id=customer_id,
            title=title,
            status=ConversationStatus.ACTIVE,
        )
        return await self.conv_repo.create(conv)

    async def get_conversation(
        self, conversation_id: uuid.UUID, current_user: User
    ) -> Conversation:
        """Lấy thông tin hội thoại và kiểm tra quyền truy cập."""
        conv = await self.conv_repo.get_with_messages(conversation_id)
        if not conv:
            raise NotFoundException(f"Không tìm thấy cuộc hội thoại ID: {conversation_id}")
        self._verify_ownership(conv, current_user)
        return conv

    async def list_conversations(
        self, current_user: User, skip: int = 0, limit: int = 50
    ) -> List[Conversation]:
        """Lấy danh sách hội thoại: Khách hàng chỉ thấy của mình, Admin/Staff thấy tất cả."""
        if current_user.role == UserRole.CUSTOMER:
            return await self.conv_repo.list_by_customer(
                customer_id=current_user.id, skip=skip, limit=limit
            )
        return await self.conv_repo.list_all_conversations(skip=skip, limit=limit)

    async def update_conversation(
        self,
        conversation_id: uuid.UUID,
        update_data: ConversationUpdate,
        current_user: User,
    ) -> Conversation:
        """Cập nhật tiêu đề hoặc trạng thái hội thoại."""
        conv = await self.get_conversation(conversation_id, current_user)
        data_dict = update_data.model_dump(exclude_unset=True)
        await self.conv_repo.update(conv, data_dict)
        updated = await self.conv_repo.get_with_messages(conversation_id)
        return updated or conv

    async def get_messages(
        self, conversation_id: uuid.UUID, current_user: User
    ) -> List[Any]:
        """Lấy danh sách lịch sử tin nhắn của cuộc hội thoại."""
        await self.get_conversation(conversation_id, current_user)
        return await self.chat_repo.get_messages_by_conversation(conversation_id)

    async def process_chat(
        self,
        customer_id: uuid.UUID,
        user_message: str,
        conversation_id: Optional[uuid.UUID] = None,
        current_user: Optional[User] = None,
    ) -> ChatResponse:
        """Quy trình Chat toàn diện:

        Lưu tin nhắn user -> Lấy context -> RAG xử lý -> Lưu phản hồi AI -> Kích hoạt Handoff nếu Fallback.
        """
        # 1. Khởi tạo hội thoại mới nếu chưa có hoặc kiểm tra quyền sở hữu
        conv = None
        if conversation_id is None:
            title = user_message[:40] + ("..." if len(user_message) > 40 else "")
            conv = await self.create_conversation(customer_id, ConversationCreate(title=title))
            conversation_id = conv.id
        else:
            if current_user:
                conv = await self.get_conversation(conversation_id, current_user)
            else:
                conv = await self.conv_repo.get_by_id(conversation_id)
            if conv and (conv.title or "").strip() in ("Cuộc trò chuyện mới", "Cuộc hội thoại mới", ""):
                clean_title = user_message.strip()
                if clean_title:
                    conv.title = clean_title[:42] + ("..." if len(clean_title) > 42 else "")
                    await self.session.flush()

        # 2. NẾU ĐANG CÓ NHÂN VIÊN CSKH HỖ TRỢ TRỰC TIẾP HOẶC ĐANG CHỜ TIẾP NHẬN -> TẠM DỪNG AI BOT
        if conv and conv.status in [ConversationStatus.IN_PROGRESS, ConversationStatus.WAITING]:
            # Lưu tin nhắn khách hàng vào DB
            await self.chat_repo.add_message(
                conversation_id=conversation_id,
                sender_type=SenderType.CUSTOMER,
                message=user_message,
                is_fallback=False,
            )
            # Phát qua WebSocket để nhân viên nhận được tin nhắn tức thì
            try:
                await ws_manager.broadcast_to_conversation(
                    str(conversation_id),
                    {
                        "event": "customer_message",
                        "conversation_id": str(conversation_id),
                        "sender_type": "CUSTOMER",
                        "sender_name": current_user.full_name if current_user else "Khách hàng",
                        "message": user_message,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    }
                )
            except Exception as ws_err:
                logger.warning(f"Lỗi broadcast WebSocket customer_message: {ws_err}")

            return ChatResponse(
                conversation_id=conversation_id,
                user_message=user_message,
                answer="",
                confidence_score=1.0,
                sources=[],
                is_fallback=False,
                fallback_reason=None,
                created_at=datetime.now(timezone.utc),
            )

        # 3. Lưu tin nhắn của Khách hàng vào DB khi trò chuyện với AI Bot
        await self.chat_repo.add_message(
            conversation_id=conversation_id,
            sender_type=SenderType.CUSTOMER,
            message=user_message,
            is_fallback=False,
        )

        # 4. TỰ ĐỘNG NHẬN DIỆN Ý ĐỊNH YÊU CẦU GẶP NHÂN VIÊN CSKH (HUMAN HANDOFF INTENT)
        if is_human_handoff_intent(user_message):
            handoff_reply = (
                "Dạ em đã ghi nhận yêu cầu của Anh/Chị và chuyển tiếp tới Nhân viên CSKH. "
                "Nhân viên sẽ tham gia cuộc hội thoại ngay bây giờ để hỗ trợ mình ạ! 👨‍💼"
            )
            await self.chat_repo.add_message(
                conversation_id=conversation_id,
                sender_type=SenderType.AI,
                message=handoff_reply,
                is_fallback=True,
            )
            await self.conv_repo.update_status(conversation_id, ConversationStatus.WAITING)

            active_ticket = await self.ticket_repo.get_active_ticket_by_conversation(conversation_id)
            if not active_ticket:
                new_ticket = SupportTicket(
                    id=uuid.uuid4(),
                    conversation_id=conversation_id,
                    customer_id=customer_id,
                    subject=f"Yêu cầu hỗ trợ: {user_message[:50]}",
                    description=f"Khách hàng chủ động yêu cầu gặp nhân viên CSKH qua tin nhắn: '{user_message}'",
                    status=TicketStatus.WAITING,
                )
                await self.ticket_repo.create(new_ticket)
                logger.info(f"Đã tự động tạo SupportTicket ID: {new_ticket.id} từ Human Handoff Intent")

                try:
                    customer = await self.user_repo.get_by_id(customer_id)
                    cust_name = customer.full_name if customer else (current_user.full_name if current_user else "Khách hàng")
                    await ws_manager.broadcast_to_staff({
                        "event": "new_ticket",
                        "ticket_id": str(new_ticket.id),
                        "conversation_id": str(conversation_id),
                        "customer_name": cust_name,
                        "subject": new_ticket.subject,
                        "description": new_ticket.description,
                        "status": "WAITING",
                        "source": "CUSTOMER_INTENT",
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    })
                    await ws_manager.broadcast_to_conversation(
                        str(conversation_id),
                        {
                            "event": "ticket_created",
                            "ticket_id": str(new_ticket.id),
                            "status": "WAITING",
                        }
                    )
                except Exception as ws_err:
                    logger.warning(f"Lỗi emit WebSocket khi nhận diện intent handoff: {ws_err}")

            return ChatResponse(
                conversation_id=conversation_id,
                user_message=user_message,
                answer=handoff_reply,
                is_fallback=True,
                confidence_score=1.0,
                fallback_reason="Khách hàng chủ động yêu cầu gặp nhân viên CSKH",
                sources=[],
                created_at=datetime.now(timezone.utc),
            )

        # 5. KIỂM TRA CHITCHAT / CHÀO HỎI THÔNG THƯỜNG (KHÔNG PHẢI FALLBACK)
        chitchat_reply = self.rag_system.check_conversational_query(user_message)
        if chitchat_reply:
            full_chitchat = (
                chitchat_reply
                + "\n\n*(💡 Mẹo: Nếu Anh/Chị muốn được hỗ trợ trực tiếp từ nhân viên CSKH, hãy nhắn **'Gặp nhân viên'** bất cứ lúc nào nhé!)*"
            )
            await self.chat_repo.add_message(
                conversation_id=conversation_id,
                sender_type=SenderType.AI,
                message=full_chitchat,
                is_fallback=False,
            )
            return ChatResponse(
                conversation_id=conversation_id,
                user_message=user_message,
                answer=full_chitchat,
                is_fallback=False,
                confidence_score=1.0,
                fallback_reason=None,
                sources=[],
                created_at=datetime.now(timezone.utc),
            )

        # 6. KIỂM TRA TIN NHẮN QUÁ NGẮN / MƠ HỒ -> HỎI LẠI ĐỂ XÁC NHẬN VÀ HƯỚNG DẪN GẶP NHÂN VIÊN
        if is_too_short_or_ambiguous(user_message):
            short_clarification_reply = (
                "Dạ, câu hỏi của Anh/Chị hơi ngắn nên em chưa hiểu rõ nhu cầu của mình. "
                "Anh/Chị có thể mô tả chi tiết hơn câu hỏi (ví dụ: cần hỏi về chính sách bảo hành, "
                "đổi trả sản phẩm, thời gian giao hàng hay kiểm tra đơn hàng...) để em hỗ trợ nhanh nhất không ạ?\n\n"
                "👉 **Nếu Anh/Chị muốn gặp trực tiếp Nhân viên CSKH**, vui lòng nhắn **'Gặp nhân viên'** hoặc **'Chat với nhân viên'**, em sẽ kết nối ngay cho mình nhé!"
            )
            await self.chat_repo.add_message(
                conversation_id=conversation_id,
                sender_type=SenderType.AI,
                message=short_clarification_reply,
                is_fallback=False,
            )
            return ChatResponse(
                conversation_id=conversation_id,
                user_message=user_message,
                answer=short_clarification_reply,
                is_fallback=False,
                confidence_score=1.0,
                fallback_reason=None,
                sources=[],
                created_at=datetime.now(timezone.utc),
            )

        # 7. Lấy các tin nhắn gần nhất làm conversation context
        recent_msgs = await self.chat_repo.get_recent_messages(conversation_id, limit=6)
        formatted_history = [
            {"sender_type": m.sender_type.value, "message": m.message}
            for m in recent_msgs
        ]

        # 4. Gửi sang RAG System xử lý
        rag_res = await self.rag_system.process_question(
            question=user_message,
            conversation_id=conversation_id,
            recent_messages=formatted_history,
        )

        # 5. Lưu câu trả lời của AI vào DB
        ai_msg = await self.chat_repo.add_message(
            conversation_id=conversation_id,
            sender_type=SenderType.AI,
            message=rag_res.answer,
            is_fallback=rag_res.is_fallback,
        )

        # 6. XỬ LÝ HUMAN HANDOFF NẾU RAG XÁC ĐỊNH FALLBACK
        if rag_res.is_fallback:
            logger.info(
                f"Kích hoạt chuyển tiếp Support Ticket cho hội thoại: {conversation_id}"
            )
            # Chuyển trạng thái hội thoại sang WAITING
            await self.conv_repo.update_status(conversation_id, ConversationStatus.WAITING)

            # Kiểm tra tránh tạo nhiều ticket trùng lặp cho cùng một hội thoại đang mở
            active_ticket = await self.ticket_repo.get_active_ticket_by_conversation(conversation_id)
            if not active_ticket:
                new_ticket = SupportTicket(
                    id=uuid.uuid4(),
                    conversation_id=conversation_id,
                    customer_id=customer_id,
                    subject=f"Yêu cầu hỗ trợ: {user_message[:50]}...",
                    description=f"AI không đủ tri thức trả lời câu hỏi: '{user_message}'. Lý do: {rag_res.fallback_reason or 'Độ tương đồng tài liệu thấp'}",
                    status=TicketStatus.WAITING,
                )
                await self.ticket_repo.create(new_ticket)
                logger.info(f"Đã tự động tạo SupportTicket ID: {new_ticket.id}")

                # Emit sự kiện WebSocket thời gian thực cho Nhân viên CSKH
                try:
                    await ws_manager.broadcast_to_staff({
                        "event": "new_ticket",
                        "ticket_id": str(new_ticket.id),
                        "conversation_id": str(conversation_id),
                        "subject": new_ticket.subject,
                        "description": new_ticket.description,
                        "status": "WAITING",
                        "source": "AI_FALLBACK",
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    })
                    await ws_manager.broadcast_to_conversation(
                        str(conversation_id),
                        {
                            "event": "ticket_created",
                            "ticket_id": str(new_ticket.id),
                            "status": "WAITING",
                        }
                    )
                except Exception as ws_err:
                    logger.warning(f"Lỗi emit WebSocket khi tạo fallback ticket: {ws_err}")

        # Chuẩn bị danh sách trích dẫn
        citations = [
            SourceCitationSchema(
                document_id=c.document_id,
                filename=c.filename,
                chunk_index=c.chunk_index,
                content_excerpt=c.content_excerpt,
                similarity_score=c.similarity_score,
            )
            for c in rag_res.sources
        ]

        return ChatResponse(
            conversation_id=conversation_id,
            user_message=user_message,
            answer=rag_res.answer,
            is_fallback=rag_res.is_fallback,
            confidence_score=rag_res.confidence_score,
            fallback_reason=rag_res.fallback_reason,
            sources=citations,
            created_at=ai_msg.created_at,
        )

    async def process_chat_stream(
        self,
        customer_id: uuid.UUID,
        user_message: str,
        conversation_id: Optional[uuid.UUID] = None,
        current_user: Optional[User] = None,
    ) -> AsyncGenerator[str, None]:
        """Stream câu trả lời SSE theo từng token; chỉ lưu DB 1 lần khi stream hoàn tất."""
        def _sse(payload: dict) -> str:
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        # 1. Khởi tạo hội thoại mới nếu chưa có hoặc kiểm tra quyền sở hữu
        if conversation_id is None:
            title = user_message[:40] + ("..." if len(user_message) > 40 else "")
            conv = await self.create_conversation(customer_id, ConversationCreate(title=title))
            conversation_id = conv.id
        else:
            if current_user:
                conv = await self.get_conversation(conversation_id, current_user)
            else:
                conv = await self.conv_repo.get_by_id(conversation_id)
            if conv and (conv.title or "").strip() in ("Cuộc trò chuyện mới", "Cuộc hội thoại mới", ""):
                clean_title = user_message.strip()
                if clean_title:
                    conv.title = clean_title[:42] + ("..." if len(clean_title) > 42 else "")
                    await self.session.flush()

        yield _sse({"event": "meta", "conversation_id": str(conversation_id)})

        # 2. Nếu đang có nhân viên CSKH hỗ trợ hoặc đang chờ -> lưu tin nhắn user và broadcast
        if conv and conv.status in [ConversationStatus.IN_PROGRESS, ConversationStatus.WAITING]:
            await self.chat_repo.add_message(
                conversation_id=conversation_id,
                sender_type=SenderType.CUSTOMER,
                message=user_message,
                is_fallback=False,
            )
            try:
                await ws_manager.broadcast_to_conversation(
                    str(conversation_id),
                    {
                        "event": "customer_message",
                        "conversation_id": str(conversation_id),
                        "sender_type": "CUSTOMER",
                        "sender_name": current_user.full_name if current_user else "Khách hàng",
                        "message": user_message,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    },
                )
            except Exception as ws_err:
                logger.warning(f"Lỗi broadcast WebSocket customer_message: {ws_err}")

            yield _sse({
                "event": "done",
                "conversation_id": str(conversation_id),
                "answer": "",
                "is_fallback": False,
                "confidence_score": 1.0,
                "fallback_reason": None,
                "sources": [],
            })
            return

        # 3. Lưu tin nhắn user vào DB (1 lần)
        await self.chat_repo.add_message(
            conversation_id=conversation_id,
            sender_type=SenderType.CUSTOMER,
            message=user_message,
            is_fallback=False,
        )

        # 4. Nhận diện ý định gặp nhân viên
        if is_human_handoff_intent(user_message):
            handoff_reply = (
                "Dạ em đã ghi nhận yêu cầu của Anh/Chị và chuyển tiếp tới Nhân viên CSKH. "
                "Nhân viên sẽ tham gia cuộc hội thoại ngay bây giờ để hỗ trợ mình ạ! 👨‍💼"
            )
            await self.chat_repo.add_message(
                conversation_id=conversation_id,
                sender_type=SenderType.AI,
                message=handoff_reply,
                is_fallback=True,
            )
            await self.conv_repo.update_status(conversation_id, ConversationStatus.WAITING)
            active_ticket = await self.ticket_repo.get_active_ticket_by_conversation(conversation_id)
            if not active_ticket:
                new_ticket = SupportTicket(
                    id=uuid.uuid4(),
                    conversation_id=conversation_id,
                    customer_id=customer_id,
                    subject=f"Yêu cầu hỗ trợ: {user_message[:50]}",
                    description=f"Khách hàng chủ động yêu cầu gặp nhân viên CSKH qua tin nhắn: '{user_message}'",
                    status=TicketStatus.WAITING,
                )
                await self.ticket_repo.create(new_ticket)
            yield _sse({"event": "token", "content": handoff_reply})
            yield _sse({
                "event": "done",
                "conversation_id": str(conversation_id),
                "answer": handoff_reply,
                "is_fallback": True,
                "confidence_score": 1.0,
                "fallback_reason": "Khách hàng chủ động yêu cầu gặp nhân viên CSKH",
                "sources": [],
            })
            return

        # 5. Chitchat
        chitchat_reply = self.rag_system.check_conversational_query(user_message)
        if chitchat_reply:
            full_chitchat = (
                chitchat_reply
                + "\n\n*(💡 Mẹo: Nếu Anh/Chị muốn được hỗ trợ trực tiếp từ nhân viên CSKH, hãy nhắn **'Gặp nhân viên'** bất cứ lúc nào nhé!)*"
            )
            await self.chat_repo.add_message(
                conversation_id=conversation_id,
                sender_type=SenderType.AI,
                message=full_chitchat,
                is_fallback=False,
            )
            yield _sse({"event": "token", "content": full_chitchat})
            yield _sse({
                "event": "done",
                "conversation_id": str(conversation_id),
                "answer": full_chitchat,
                "is_fallback": False,
                "confidence_score": 1.0,
                "fallback_reason": None,
                "sources": [],
            })
            return

        # 6. Tin nhắn quá ngắn / mơ hồ
        if is_too_short_or_ambiguous(user_message):
            short_reply = (
                "Dạ, câu hỏi của Anh/Chị hơi ngắn nên em chưa hiểu rõ nhu cầu của mình. "
                "Anh/Chị có thể mô tả chi tiết hơn câu hỏi (ví dụ: cần hỏi về chính sách bảo hành, "
                "đổi trả sản phẩm, thời gian giao hàng hay kiểm tra đơn hàng...) để em hỗ trợ nhanh nhất không ạ?\n\n"
                "👉 **Nếu Anh/Chị muốn gặp trực tiếp Nhân viên CSKH**, vui lòng nhắn **'Gặp nhân viên'** hoặc **'Chat với nhân viên'**, em sẽ kết nối ngay cho mình nhé!"
            )
            await self.chat_repo.add_message(
                conversation_id=conversation_id,
                sender_type=SenderType.AI,
                message=short_reply,
                is_fallback=False,
            )
            yield _sse({"event": "token", "content": short_reply})
            yield _sse({
                "event": "done",
                "conversation_id": str(conversation_id),
                "answer": short_reply,
                "is_fallback": False,
                "confidence_score": 1.0,
                "fallback_reason": None,
                "sources": [],
            })
            return

        # 7. Lấy tối đa 6 tin gần nhất và stream từ RAGSystem
        recent_msgs = await self.chat_repo.get_recent_messages(conversation_id, limit=6)
        formatted_history = [
            {"sender_type": m.sender_type.value, "message": m.message}
            for m in recent_msgs
        ]

        done_payload = None
        try:
            async for item in self.rag_system.stream_question(
                question=user_message,
                conversation_id=conversation_id,
                recent_messages=formatted_history,
            ):
                if item.get("type") == "token":
                    yield _sse({"event": "token", "content": item["content"]})
                elif item.get("type") == "done":
                    done_payload = item

            if not done_payload:
                yield _sse({"event": "error", "message": "Stream kết thúc bất thường trước khi hoàn tất câu trả lời."})
                return

            # Lưu câu trả lời AI vào DB đúng 1 lần sau khi stream hoàn tất
            await self.chat_repo.add_message(
                conversation_id=conversation_id,
                sender_type=SenderType.AI,
                message=done_payload["answer"],
                is_fallback=done_payload["is_fallback"],
            )

            if done_payload["is_fallback"]:
                await self.conv_repo.update_status(conversation_id, ConversationStatus.WAITING)
                active_ticket = await self.ticket_repo.get_active_ticket_by_conversation(conversation_id)
                if not active_ticket:
                    new_ticket = SupportTicket(
                        id=uuid.uuid4(),
                        conversation_id=conversation_id,
                        customer_id=customer_id,
                        subject=f"Yêu cầu hỗ trợ: {user_message[:50]}...",
                        description=f"AI không đủ tri thức trả lời câu hỏi: '{user_message}'. Lý do: {done_payload.get('fallback_reason') or 'Độ tương đồng tài liệu thấp'}",
                        status=TicketStatus.WAITING,
                    )
                    await self.ticket_repo.create(new_ticket)

            citations = [
                {
                    "document_id": c.document_id,
                    "filename": c.filename,
                    "chunk_index": c.chunk_index,
                    "content_excerpt": c.content_excerpt,
                    "similarity_score": c.similarity_score,
                }
                for c in done_payload.get("sources", [])
            ]

            yield _sse({
                "event": "done",
                "conversation_id": str(conversation_id),
                "answer": done_payload["answer"],
                "is_fallback": done_payload["is_fallback"],
                "confidence_score": done_payload["confidence_score"],
                "fallback_reason": done_payload.get("fallback_reason"),
                "sources": citations,
            })

        except Exception as exc:
            logger.error(f"Lỗi trong quá trình stream RAG ({conversation_id}): {exc}", exc_info=True)
            yield _sse({"event": "error", "message": f"Lỗi xử lý phản hồi: {str(exc)}"})
