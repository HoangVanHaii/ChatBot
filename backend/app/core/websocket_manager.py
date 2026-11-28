"""WebSocket Connection Manager Module

Manages active WebSocket connections grouped by conversation_id,
and global staff connections for instant real-time notifications
(such as new customer support requests and staff replies).
"""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Set
from fastapi import WebSocket

logger = logging.getLogger("app.websocket_manager")


class WebSocketConnectionManager:
    """Quản lý các kết nối WebSocket thời gian thực theo hội thoại và kênh nhân viên hỗ trợ."""

    def __init__(self) -> None:
        # Dictionary lưu danh sách WebSocket theo từng conversation_id: { "conv_id": { ws1, ws2 } }
        self._rooms: Dict[str, Set[WebSocket]] = {}
        # Set lưu danh sách WebSocket của các nhân viên CSKH đang mở dashboard
        self._staff_connections: Set[WebSocket] = set()

    # --------------------------------------------------------------------------
    # CONVERSATION ROOMS (Customer + Assigned Staff)
    # --------------------------------------------------------------------------
    async def connect(self, conversation_id: str, websocket: WebSocket) -> None:
        """Chấp nhận kết nối WebSocket và đưa vào phòng chat của cuộc hội thoại."""
        await websocket.accept()
        conv_key = str(conversation_id)
        if conv_key not in self._rooms:
            self._rooms[conv_key] = set()
        self._rooms[conv_key].add(websocket)
        logger.info(
            f"[WebSocket] Client đã kết nối vào phòng {conv_key}. "
            f"Tổng kết nối trong phòng: {len(self._rooms[conv_key])}"
        )

    def disconnect(self, conversation_id: str, websocket: WebSocket) -> None:
        """Gỡ kết nối WebSocket khỏi phòng chat khi người dùng ngắt kết nối."""
        conv_key = str(conversation_id)
        if conv_key in self._rooms:
            self._rooms[conv_key].discard(websocket)
            if not self._rooms[conv_key]:
                del self._rooms[conv_key]
        logger.info(f"[WebSocket] Client đã ngắt kết nối khỏi phòng {conv_key}.")

    async def broadcast_to_conversation(
        self, conversation_id: str, payload: Dict[str, Any]
    ) -> int:
        """Phát tin nhắn thời gian thực tới tất cả các client đang kết nối trong conversation này.

        Returns:
            Số lượng client đã nhận được tin nhắn thành công.
        """
        conv_key = str(conversation_id)
        connections = self._rooms.get(conv_key)
        if not connections:
            logger.debug(f"[WebSocket] Không có client nào đang lắng nghe phòng {conv_key}.")
            return 0

        if "timestamp" not in payload:
            payload["timestamp"] = datetime.now(timezone.utc).isoformat()

        delivered_count = 0
        dead_connections: List[WebSocket] = []

        for ws in list(connections):
            try:
                await ws.send_json(payload)
                delivered_count += 1
            except Exception as exc:
                logger.warning(f"[WebSocket] Lỗi gửi tin nhắn cho client tại phòng {conv_key}: {exc}")
                dead_connections.append(ws)

        for dead_ws in dead_connections:
            self.disconnect(conv_key, dead_ws)

        logger.info(
            f"[WebSocket] Đã broadcast sự kiện '{payload.get('event')}' "
            f"tới {delivered_count} client(s) trong phòng {conv_key}."
        )
        return delivered_count

    # --------------------------------------------------------------------------
    # STAFF NOTIFICATION CHANNEL (All Support Staff / Admins)
    # --------------------------------------------------------------------------
    async def connect_staff(self, websocket: WebSocket) -> None:
        """Chấp nhận kết nối của nhân viên CSKH vào kênh thông báo ticket toàn hệ thống."""
        await websocket.accept()
        self._staff_connections.add(websocket)
        logger.info(
            f"[WebSocket Staff] Nhân viên CSKH đã kết nối kênh trực tiếp. "
            f"Tổng staff online: {len(self._staff_connections)}"
        )

    def disconnect_staff(self, websocket: WebSocket) -> None:
        """Gỡ nhân viên khỏi kênh thông báo."""
        self._staff_connections.discard(websocket)
        logger.info(
            f"[WebSocket Staff] Nhân viên ngắt kết nối. Còn lại: {len(self._staff_connections)}"
        )

    async def broadcast_to_staff(self, payload: Dict[str, Any]) -> int:
        """Phát thông báo thời gian thực (ví dụ: có ticket mới) tới toàn bộ nhân viên CSKH online."""
        if not self._staff_connections:
            logger.debug("[WebSocket Staff] Chưa có nhân viên CSKH nào đang mở kênh WebSocket.")
            return 0

        if "timestamp" not in payload:
            payload["timestamp"] = datetime.now(timezone.utc).isoformat()

        delivered = 0
        dead_ws: List[WebSocket] = []

        for ws in list(self._staff_connections):
            try:
                await ws.send_json(payload)
                delivered += 1
            except Exception as exc:
                logger.warning(f"[WebSocket Staff] Lỗi gửi thông báo cho staff: {exc}")
                dead_ws.append(ws)

        for ws in dead_ws:
            self.disconnect_staff(ws)

        logger.info(
            f"[WebSocket Staff] Đã broadcast sự kiện '{payload.get('event')}' "
            f"tới {delivered} nhân viên CSKH."
        )
        return delivered

    def get_active_count(self, conversation_id: str) -> int:
        """Lấy số lượng kết nối đang hoạt động trong một cuộc hội thoại."""
        return len(self._rooms.get(str(conversation_id), set()))

    def get_staff_count(self) -> int:
        """Lấy số lượng nhân viên đang kết nối."""
        return len(self._staff_connections)


# Global singleton instance
ws_manager = WebSocketConnectionManager()
