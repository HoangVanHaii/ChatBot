"""WebSocket API Endpoints Module

Provides real-time bi-directional WebSocket communication for chat rooms,
allowing customers and support staff to receive instant message notifications.
"""

from datetime import datetime, timezone
import json
import logging
from typing import Optional
import uuid
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from app.core.security import decode_access_token
from app.core.websocket_manager import ws_manager
from app.db.database import AsyncSessionLocal
from app.models.enums import SenderType, UserRole
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_repository import UserRepository

logger = logging.getLogger("app.api.v1.ws")

router = APIRouter(tags=["WebSocket Realtime Chat"])


@router.websocket("/ws/chat/{conversation_id}")
@router.websocket("/chat/{conversation_id}")
async def websocket_chat_endpoint(
    websocket: WebSocket,
    conversation_id: uuid.UUID,
    token: Optional[str] = Query(default=None),
) -> None:
    """WebSocket endpoint kết nối thời gian thực cho cuộc hội thoại.

    - Xác thực người dùng qua JWT Access Token truyền trong query param `?token=...`
    - Kiểm tra quyền truy cập (Khách hàng chỉ xem hội thoại của mình; CSKH/Admin xem được tất cả).
    - Tiếp nhận và phát (broadcast) tin nhắn thời gian thực khi nhân viên CSKH trả lời.
    """
    # 1. Trích xuất token từ query param hoặc header
    auth_token = token
    if not auth_token:
        headers = dict(websocket.headers)
        auth_header = headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            auth_token = auth_header.split(" ", 1)[1].strip()

    if not auth_token:
        logger.warning(f"[WS Auth] Từ chối kết nối conversation {conversation_id}: Thiếu access token.")
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Thiếu Access Token xác thực",
        )
        return

    # 2. Giải mã và kiểm tra tính hợp lệ của token
    payload = decode_access_token(auth_token)
    if not payload:
        logger.warning(f"[WS Auth] Token không hợp lệ cho conversation {conversation_id}.")
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Token không hợp lệ hoặc đã hết hạn",
        )
        return

    user_id_str = payload.get("sub")
    if not user_id_str:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Token thiếu thông tin subject (user_id)",
        )
        return

    # 3. Mở session database để kiểm tra quyền truy cập
    async with AsyncSessionLocal() as session:
        user_repo = UserRepository(session)
        conv_repo = ConversationRepository(session)

        user = await user_repo.get_by_id(uuid.UUID(user_id_str))
        if not user or not user.is_active:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="Tài khoản không tồn tại hoặc đã bị khóa",
            )
            return

        conversation = await conv_repo.get_by_id(conversation_id)
        if not conversation:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="Cuộc hội thoại không tồn tại trong hệ thống",
            )
            return

        # Khách hàng chỉ được phép kết nối vào cuộc hội thoại của chính mình
        if user.role == UserRole.CUSTOMER and conversation.customer_id != user.id:
            logger.warning(f"[WS Auth] User {user.id} cố truy cập conversation {conversation_id} không thuộc quyền.")
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="Không có quyền truy cập cuộc hội thoại này",
            )
            return

    # 4. Chấp nhận kết nối và thêm vào WebSocket Manager
    conv_id_str = str(conversation_id)
    await ws_manager.connect(conv_id_str, websocket)

    # Gửi gói tin thông báo kết nối thành công ban đầu
    try:
        await websocket.send_json(
            {
                "event": "connected",
                "conversation_id": conv_id_str,
                "user_id": str(user.id),
                "user_name": user.full_name,
                "role": user.role.value,
                "message": "Kết nối WebSocket thời gian thực thành công.",
            }
        )
    except Exception as exc:
        logger.warning(f"[WS Init] Lỗi gửi thông báo connected: {exc}")

    # 5. Vòng lặp lắng nghe tin nhắn / ping pong từ client
    try:
        while True:
            text_data = await websocket.receive_text()
            if text_data == "ping":
                await websocket.send_text("pong")
                continue

            try:
                msg_data = json.loads(text_data)
                action = msg_data.get("action")
                if action == "ping":
                    await websocket.send_json({"event": "pong"})
                elif action == "send_message":
                    # Bắn socket tin nhắn trực tiếp qua WebSocket hai chiều
                    msg_text = msg_data.get("message", "").strip()
                    if msg_text:
                        is_staff = user.role in [UserRole.SUPPORT_STAFF, UserRole.ADMIN]
                        sender_type = SenderType.STAFF if is_staff else SenderType.CUSTOMER

                        async with AsyncSessionLocal() as session:
                            from app.repositories.chat_history_repository import ChatHistoryRepository
                            chat_repo = ChatHistoryRepository(session)
                            await chat_repo.add_message(
                                conversation_id=conversation_id,
                                sender_type=sender_type,
                                message=msg_text,
                                is_fallback=False,
                            )
                            await session.commit()

                        event_type = "staff_reply" if is_staff else "customer_message"
                        await ws_manager.broadcast_to_conversation(
                            conv_id_str,
                            {
                                "event": event_type,
                                "conversation_id": conv_id_str,
                                "sender_type": sender_type.value,
                                "sender_name": user.full_name,
                                "message": msg_text,
                                "created_at": datetime.now(timezone.utc).isoformat(),
                            },
                        )
            except Exception as e:
                logger.warning(f"[WS Chat Event Error]: {e}")
    except WebSocketDisconnect:
        ws_manager.disconnect(conv_id_str, websocket)
    except Exception as exc:
        logger.warning(f"[WS Error] Exception trong kết nối WebSocket conversation {conv_id_str}: {exc}")
        ws_manager.disconnect(conv_id_str, websocket)


@router.websocket("/ws/support/tickets")
@router.websocket("/ws/staff")
async def websocket_staff_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(default=None),
) -> None:
    """WebSocket endpoint thời gian thực dành cho Nhân viên CSKH và Quản trị viên.

    - Xác thực JWT Access Token: Yêu cầu vai trò SUPPORT_STAFF hoặc ADMIN.
    - Nhận thông báo tức thì ngay khi Khách hàng yêu cầu hỗ trợ (Ticket mới sinh ra).
    - Cập nhật danh sách yêu cầu hỗ trợ theo thời gian thực mà không cần tải lại trang.
    """
    auth_token = token
    if not auth_token:
        headers = dict(websocket.headers)
        auth_header = headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            auth_token = auth_header.split(" ", 1)[1].strip()

    if not auth_token:
        logger.warning("[WS Staff] Từ chối kết nối: Thiếu access token.")
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Thiếu Access Token xác thực",
        )
        return

    payload = decode_access_token(auth_token)
    if not payload:
        logger.warning("[WS Staff] Token không hợp lệ.")
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Token không hợp lệ hoặc đã hết hạn",
        )
        return

    user_id_str = payload.get("sub")
    if not user_id_str:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Token thiếu thông tin subject (user_id)",
        )
        return

    async with AsyncSessionLocal() as session:
        user_repo = UserRepository(session)
        user = await user_repo.get_by_id(uuid.UUID(user_id_str))
        if not user or not user.is_active:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="Tài khoản không tồn tại hoặc đã bị khóa",
            )
            return

        if user.role not in [UserRole.SUPPORT_STAFF, UserRole.ADMIN]:
            logger.warning(f"[WS Staff] User {user.id} ({user.role}) cố truy cập kênh CSKH.")
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="Chỉ Nhân viên CSKH và Admin mới được kết nối kênh này",
            )
            return

    await ws_manager.connect_staff(websocket)

    try:
        await websocket.send_json(
            {
                "event": "staff_connected",
                "user_id": str(user.id),
                "user_name": user.full_name,
                "role": user.role.value,
                "message": "Kết nối kênh tiếp nhận yêu cầu CSKH thời gian thực thành công.",
            }
        )
    except Exception as exc:
        logger.warning(f"[WS Staff Init] Lỗi gửi tin connected: {exc}")

    try:
        while True:
            text_data = await websocket.receive_text()
            if text_data == "ping":
                await websocket.send_text("pong")
                continue
            try:
                msg_data = json.loads(text_data)
                action = msg_data.get("action")
                if action == "ping":
                    await websocket.send_json({"event": "pong"})
                elif action == "reply_ticket":
                    ticket_id_str = msg_data.get("ticket_id")
                    reply_msg = msg_data.get("message", "").strip()
                    if ticket_id_str and reply_msg:
                        async with AsyncSessionLocal() as session:
                            from app.services.support_service import SupportService
                            support_svc = SupportService(session)
                            await support_svc.reply_to_customer(
                                uuid.UUID(ticket_id_str), user, reply_msg
                            )
                            await session.commit()
                        await websocket.send_json(
                            {
                                "event": "reply_sent",
                                "ticket_id": ticket_id_str,
                                "message": reply_msg,
                            }
                        )
            except Exception as e:
                logger.warning(f"[WS Staff Event Error]: {e}")
    except WebSocketDisconnect:
        ws_manager.disconnect_staff(websocket)
    except Exception as exc:
        logger.warning(f"[WS Staff Error] {exc}")
        ws_manager.disconnect_staff(websocket)
