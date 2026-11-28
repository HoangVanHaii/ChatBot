"""Test Complete Bi-directional Real-time Socket & Notification Flow

Verifies:
1. Support Staff connects to `/ws/support/tickets`.
2. Customer submits a support ticket (`POST /support/tickets`).
   -> Support Staff immediately receives the 'new_ticket' event over WebSocket (NO reload required).
3. Customer connects to `/ws/chat/{conv_id}`.
4. Support Staff replies to the ticket (`POST /support/tickets/{id}/reply`).
   -> Customer immediately receives the 'staff_reply' event over WebSocket (NO reload required).
"""

import asyncio
import json
import logging
import httpx
import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("test_bidirectional_socket")

BASE_HTTP = "http://localhost:8000/api/v1"
BASE_WS = "ws://localhost:8000/api/v1"


async def main():
    async with httpx.AsyncClient(base_url=BASE_HTTP, timeout=15.0) as client:
        # 1. Login Staff & Customer
        staff_login = await client.post("/auth/login", json={"email": "staff@example.com", "password": "Staff@123456"})
        assert staff_login.status_code == 200, f"Staff login failed: {staff_login.text}"
        staff_token = staff_login.json()["access_token"]
        staff_headers = {"Authorization": f"Bearer {staff_token}"}

        cust_login = await client.post("/auth/login", json={"email": "customer@example.com", "password": "Customer@123456"})
        assert cust_login.status_code == 200, f"Cust login failed: {cust_login.text}"
        cust_token = cust_login.json()["access_token"]
        cust_headers = {"Authorization": f"Bearer {cust_token}"}

        logger.info("✅ 1. Đăng nhập thành công cả Nhân viên CSKH và Khách hàng.")

        # 2. Staff opens WebSocket connection to Staff Notification Channel
        staff_ws_url = f"{BASE_WS}/ws/support/tickets?token={staff_token}"
        logger.info(f"2. Nhân viên CSKH mở kết nối WebSocket: {staff_ws_url}")

        async with websockets.connect(staff_ws_url) as staff_ws:
            staff_init = json.loads(await asyncio.wait_for(staff_ws.recv(), timeout=5.0))
            assert staff_init.get("event") == "staff_connected"
            logger.info(f"   Nhân viên đã sẵn sàng trực tuyến: {staff_init.get('user_name')}")

            # 3. Customer creates a conversation
            conv_resp = await client.post(
                "/conversations",
                headers=cust_headers,
                json={"title": "Hội thoại kiểm thử Realtime Socket 2 chiều"},
            )
            assert conv_resp.status_code == 201
            conv_id = conv_resp.json()["id"]

            # 4. Customer submits a new support ticket
            ticket_subject = "Khách hàng cần tư vấn hỗ trợ kỹ thuật gấp"
            logger.info("3. Khách hàng bấm gửi yêu cầu CSKH (POST /support/tickets)...")
            ticket_resp = await client.post(
                "/support/tickets",
                headers=cust_headers,
                json={
                    "conversation_id": conv_id,
                    "subject": ticket_subject,
                    "description": "Tôi cần gặp trực tiếp nhân viên ngay bây giờ.",
                },
            )
            assert ticket_resp.status_code == 201
            ticket_id = ticket_resp.json()["id"]

            # 5. VERIFY STAFF RECEIVES 'new_ticket' IN REAL-TIME OVER WEBSOCKET
            logger.info("4. Chờ WebSocket đẩy thông báo ticket mới tới Nhân viên CSKH...")
            staff_ticket_event = json.loads(await asyncio.wait_for(staff_ws.recv(), timeout=5.0))
            logger.info(f"   🎉 NHÂN VIÊN ĐÃ NHẬN TICKET MỚI QUA SOCKET: {staff_ticket_event}")
            assert staff_ticket_event.get("event") == "new_ticket"
            assert staff_ticket_event.get("ticket_id") == ticket_id
            assert staff_ticket_event.get("subject") == ticket_subject

            # 6. Customer opens WebSocket connection to their chat room
            cust_ws_url = f"{BASE_WS}/ws/chat/{conv_id}?token={cust_token}"
            logger.info(f"5. Khách hàng mở kết nối WebSocket vào phòng chat: {cust_ws_url}")

            async with websockets.connect(cust_ws_url) as cust_ws:
                cust_init = json.loads(await asyncio.wait_for(cust_ws.recv(), timeout=5.0))
                assert cust_init.get("event") == "connected"

                # 7. Staff replies to the ticket
                staff_reply_content = "Chào Anh/Chị! Em là nhân viên hỗ trợ trực tiếp. Em sẵn sàng trợ giúp ngay ạ!"
                logger.info(f"6. Nhân viên trả lời ticket: '{staff_reply_content}'...")
                reply_resp = await client.post(
                    f"/support/tickets/{ticket_id}/reply",
                    headers=staff_headers,
                    json={"message": staff_reply_content},
                )
                assert reply_resp.status_code == 200

                # 8. VERIFY CUSTOMER RECEIVES 'staff_reply' IN REAL-TIME OVER WEBSOCKET
                logger.info("7. Chờ WebSocket đẩy câu trả lời của Nhân viên tới Khách hàng...")
                cust_msg_event = json.loads(await asyncio.wait_for(cust_ws.recv(), timeout=5.0))
                logger.info(f"   🎉 KHÁCH HÀNG ĐÃ NHẬN CÂU TRẢ LỜI QUA SOCKET: {cust_msg_event}")
                assert cust_msg_event.get("event") == "staff_reply"
                assert cust_msg_event.get("conversation_id") == conv_id
                assert cust_msg_event.get("message") == staff_reply_content
                assert cust_msg_event.get("sender_type") == "STAFF"

    print("\n" + "=" * 80)
    print("🏆 XÁC NHẬN: CẢ 2 CHIỀU SOCKET (STAFF NHẬN YÊU CẦU & KHÁCH NHẬN TRẢ LỜI) ĐỀU HOẠT ĐỘNG HOÀN HẢO!")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())

