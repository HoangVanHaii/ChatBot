"""Test Realtime WebSocket when Support Staff replies to Customer Ticket

Workflow:
1. Customer logs in and creates a conversation + support ticket.
2. Customer connects to WebSocket: ws://localhost:8000/api/v1/ws/chat/{conv_id}?token={cust_token}
3. Receives initial 'connected' event.
4. Support Staff logs in and replies to the ticket via POST /support/tickets/{ticket_id}/reply.
5. Customer receives the 'staff_reply' event in real-time over WebSocket with exact message content.
"""

import asyncio
import json
import logging
import sys
import httpx
import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("test_websocket")

BASE_HTTP_URL = "http://localhost:8000/api/v1"
BASE_WS_URL = "ws://localhost:8000/api/v1"


async def main():
    async with httpx.AsyncClient(base_url=BASE_HTTP_URL, timeout=15.0) as client:
        # 1. Login Customer
        logger.info("1. Đăng nhập tài khoản Khách hàng...")
        cust_login_resp = await client.post(
            "/auth/login",
            json={"email": "customer@example.com", "password": "Customer@123456"},
        )
        assert cust_login_resp.status_code == 200, f"Customer login failed: {cust_login_resp.text}"
        cust_token = cust_login_resp.json()["access_token"]
        cust_headers = {"Authorization": f"Bearer {cust_token}"}

        # 2. Login Staff
        logger.info("2. Đăng nhập tài khoản Nhân viên CSKH...")
        staff_login_resp = await client.post(
            "/auth/login",
            json={"email": "staff@example.com", "password": "Staff@123456"},
        )
        assert staff_login_resp.status_code == 200, f"Staff login failed: {staff_login_resp.text}"
        staff_token = staff_login_resp.json()["access_token"]
        staff_headers = {"Authorization": f"Bearer {staff_token}"}

        # 3. Customer creates a conversation
        logger.info("3. Khách hàng tạo cuộc hội thoại mới...")
        conv_resp = await client.post(
            "/conversations",
            json={"title": "Hội thoại tư vấn hỗ trợ trực tiếp"},
            headers=cust_headers,
        )
        assert conv_resp.status_code == 201, f"Create conv failed: {conv_resp.text}"
        conv_id = conv_resp.json()["id"]
        logger.info(f"   Conv ID: {conv_id}")

        # 4. Customer creates a Support Ticket
        logger.info("4. Khách hàng bấm yêu cầu hỗ trợ (tạo Support Ticket)...")
        ticket_resp = await client.post(
            "/support/tickets",
            json={
                "conversation_id": conv_id,
                "subject": "Cần hỗ trợ về chính sách đổi trả hàng",
                "description": "Tôi cần nhân viên tư vấn trực tiếp.",
            },
            headers=cust_headers,
        )
        assert ticket_resp.status_code == 201, f"Create ticket failed: {ticket_resp.text}"
        ticket_id = ticket_resp.json()["id"]
        logger.info(f"   Ticket ID: {ticket_id}")

        # 5. Connect WebSocket as Customer
        ws_url = f"{BASE_WS_URL}/ws/chat/{conv_id}?token={cust_token}"
        logger.info(f"5. Khách hàng kết nối WebSocket tới: {ws_url} ...")

        async with websockets.connect(ws_url) as ws:
            # 6. Verify initial connected event
            init_msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
            init_data = json.loads(init_msg)
            logger.info(f"   Nhận tin khởi tạo từ WebSocket: {init_data}")
            assert init_data.get("event") == "connected", f"Expected 'connected', got {init_data}"
            assert init_data.get("conversation_id") == conv_id

            # 7. Staff sends a reply via REST API
            reply_text = "Dạ chào Anh/Chị! Em là nhân viên hỗ trợ. Em đã nhận được yêu cầu của Anh/Chị qua hệ thống!"
            logger.info(f"6. Nhân viên CSKH gửi phản hồi qua REST API: '{reply_text}' ...")
            staff_reply_resp = await client.post(
                f"/support/tickets/{ticket_id}/reply",
                json={"message": reply_text},
                headers=staff_headers,
            )
            assert staff_reply_resp.status_code == 200, f"Staff reply failed: {staff_reply_resp.text}"
            logger.info("   Nhân viên đã gửi thành công qua REST API.")

            # 8. Customer receives real-time broadcast message via WebSocket
            logger.info("7. Chờ tin nhắn thời gian thực qua WebSocket từ phía Khách hàng...")
            ws_reply_msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
            ws_reply_data = json.loads(ws_reply_msg)
            logger.info(f"   🎉 ĐÃ NHẬN TIN NHẮN TỪ WEBSOCKET: {ws_reply_data}")

            # Verify WebSocket payload
            assert ws_reply_data.get("event") == "staff_reply", f"Unexpected event: {ws_reply_data}"
            assert ws_reply_data.get("conversation_id") == conv_id
            assert ws_reply_data.get("ticket_id") == ticket_id
            assert ws_reply_data.get("sender_type") == "STAFF"
            assert ws_reply_data.get("message") == reply_text
            assert "sender_name" in ws_reply_data

            # 9. Test Ping / Pong over WebSocket
            logger.info("8. Kiểm tra cơ chế ping/pong qua WebSocket...")
            await ws.send("ping")
            pong = await asyncio.wait_for(ws.recv(), timeout=3.0)
            assert pong == "pong", f"Expected pong, got {pong}"
            logger.info("   Cơ chế ping/pong hoạt động chuẩn xác.")

    print("\n" + "=" * 80)
    print("✅ TOÀN BỘ KIỂM THỬ WEBSOCKET KHI NHÂN VIÊN CSKH TRẢ LỜI ĐÃ THÀNH CÔNG RỰC RỠ!")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
