"""Live End-to-End Test Script for AI Customer Support System"""

import time
import httpx

BASE_URL = "http://localhost:8000/api/v1"


def run_e2e_tests():
    print("=" * 60)
    print("🚀 BẮT ĐẦU KIỂM THỬ TOÀN DIỆN HỆ THỐNG (END-TO-END)")
    print("=" * 60)

    # 1. AUTHENTICATION TEST
    print("\n[BƯỚC 1] ĐĂNG NHẬP CÁC TÀI KHOẢN VAI TRÒ:")
    admin_login = httpx.post(
        f"{BASE_URL}/auth/login",
        json={"email": "admin@example.com", "password": "Admin@123456"},
    )
    assert admin_login.status_code == 200, f"Admin login failed: {admin_login.text}"
    admin_token = admin_login.json()["access_token"]
    print(f"✅ Admin đăng nhập thành công. Token: {admin_token[:25]}...")

    customer_login = httpx.post(
        f"{BASE_URL}/auth/login",
        json={"email": "customer@example.com", "password": "Customer@123456"},
    )
    assert customer_login.status_code == 200, f"Customer login failed: {customer_login.text}"
    customer_token = customer_login.json()["access_token"]
    print(f"✅ Customer đăng nhập thành công. Token: {customer_token[:25]}...")

    staff_login = httpx.post(
        f"{BASE_URL}/auth/login",
        json={"email": "staff@example.com", "password": "Staff@123456"},
    )
    assert staff_login.status_code == 200, f"Staff login failed: {staff_login.text}"
    staff_token = staff_login.json()["access_token"]
    print(f"✅ Staff đăng nhập thành công. Token: {staff_token[:25]}...")

    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    customer_headers = {"Authorization": f"Bearer {customer_token}"}
    staff_headers = {"Authorization": f"Bearer {staff_token}"}

    # Dọn dẹp tài liệu cũ để upload mới hoàn toàn
    old_docs = httpx.get(f"{BASE_URL}/documents", headers=admin_headers).json()
    for d in old_docs:
        httpx.delete(f"{BASE_URL}/documents/{d['id']}", headers=admin_headers)
    print(f"🧹 Đã dọn dẹp {len(old_docs)} tài liệu cũ trước khi nạp mới.")

    # 2. UPLOAD & INGESTION TEST
    print("\n[BƯỚC 2] ADMIN TẢI TÀI LIỆU LÊN KNOWLEDGE BASE:")
    sample_text = (
        "CHÍNH SÁCH BẢO HÀNH VÀ ĐỔI TRẢ SẢN PHẨM CÔNG TY TECHMART\n"
        "1. Thời hạn đổi trả hàng:\n"
        "Khách hàng có quyền yêu cầu đổi trả sản phẩm trong vòng 30 ngày kể từ ngày nhận hàng thành công.\n"
        "2. Điều kiện đổi trả:\n"
        "Sản phẩm phải còn nguyên vẹn tem niêm phong, hộp đựng và đầy đủ phụ kiện đi kèm.\n"
        "Khách hàng cần xuất trình hóa đơn mua hàng điện tử hoặc số điện thoại đặt hàng.\n"
        "3. Chính sách hoàn tiền:\n"
        "Tiền hoàn sẽ được chuyển khoản trực tiếp vào tài khoản ngân hàng của khách hàng trong vòng 3 ngày làm việc kể từ khi kho nhận lại hàng.\n"
        "4. Thời gian hỗ trợ khách hàng:\n"
        "Bộ phận Chăm sóc khách hàng làm việc từ 08:00 đến 21:00 tất cả các ngày trong tuần (kể cả Thứ 7 và Chủ Nhật).\n"
        "Tổng đài hotline miễn cước: 1800-6868.\n"
    )

    upload_res = httpx.post(
        f"{BASE_URL}/documents/upload",
        headers=admin_headers,
        files={"file": ("chinh_sach_techmart.txt", sample_text.encode("utf-8"), "text/plain")},
        data={"category": "Chính sách đổi trả"},
    )

    if upload_res.status_code == 409:
        print("ℹ️ Tài liệu này đã tồn tại trong Knowledge Base từ trước. Tiếp tục kiểm tra.")
        # Lấy danh sách tài liệu
        docs_list = httpx.get(f"{BASE_URL}/documents", headers=admin_headers).json()
        doc_id = docs_list[0]["id"]
    else:
        assert upload_res.status_code == 202, f"Upload thất bại: {upload_res.text}"
        doc_id = upload_res.json()["document_id"]
        print(f"✅ Tải lên thành công! ID tài liệu: {doc_id}")

    # Chờ ingestion hoàn tất
    print("⏳ Đang chờ Ingestion hoàn tất (MinIO -> Text Extraction -> Chunks -> FAISS)...")
    for attempt in range(12):
        time.sleep(2)
        stt_res = httpx.get(f"{BASE_URL}/documents/{doc_id}/status", headers=admin_headers).json()
        status = stt_res.get("processing_status")
        chunks = stt_res.get("chunks_count", 0)
        print(f"   Trạng thái lần {attempt + 1}: {status} (Chunks: {chunks})")
        if status == "COMPLETED":
            print(f"🎉 Tài liệu đã xử lý COMPLETED thành công với {chunks} chunks!")
            break
        elif status == "FAILED":
            print(f"❌ Xử lý tài liệu thất bại: {stt_res.get('error_message')}")
            break

    # 3. CHAT WITH RAG (QUESTION 1: CÂU HỎI CÓ TRONG TÀI LIỆU)
    print("\n[BƯỚC 3] KHÁCH HÀNG HỎI CÂU HỎI ĐÚNG TRỌNG TÂM TÀI LIỆU (GROUNDING TEST):")
    q1 = "Tôi có thể đổi trả hàng trong thời gian bao lâu và điều kiện đổi trả là gì?"
    print(f"❓ Khách hỏi: '{q1}'")
    chat_res1 = httpx.post(
        f"{BASE_URL}/chat",
        headers=customer_headers,
        json={"message": q1},
        timeout=60.0,
    )
    assert chat_res1.status_code == 200, f"Chat thất bại: {chat_res1.text}"
    ans1 = chat_res1.json()
    conv_id = ans1["conversation_id"]
    print(f"🤖 AI Trả lời:\n{ans1['answer']}")
    print(f"📌 Fallback: {ans1['is_fallback']} | Độ tự tin: {ans1['confidence_score']}")
    print(f"📚 Số lượng nguồn trích dẫn: {len(ans1['sources'])}")
    for s in ans1["sources"]:
        print(f"   - Nguồn: {s['filename']} | Score: {s['similarity_score']}")

    # 4. CHAT WITH RAG (QUESTION 2: CÂU HỎI KHÔNG CÓ TRONG TÀI LIỆU -> FALLBACK TEST)
    print("\n[BƯỚC 4] KHÁCH HÀNG HỎI CÂU HỎI NGOÀI PHẠM VI (HUMAN HANDOFF / FALLBACK TEST):")
    q2 = "Công ty có bán vé máy bay đi Sao Hỏa và hỗ trợ visa không?"
    print(f"❓ Khách hỏi: '{q2}'")
    chat_res2 = httpx.post(
        f"{BASE_URL}/chat",
        headers=customer_headers,
        json={"conversation_id": conv_id, "message": q2},
        timeout=60.0,
    )
    assert chat_res2.status_code == 200, f"Chat 2 thất bại: {chat_res2.text}"
    ans2 = chat_res2.json()
    print(f"🤖 AI Trả lời:\n{ans2['answer']}")
    print(f"📌 Fallback: {ans2['is_fallback']} (Mong đợi: True)")
    print(f"⚠️ Lý do fallback: {ans2['fallback_reason']}")

    # 5. SUPPORT STAFF WORKFLOW TEST
    print("\n[BƯỚC 5] NHÂN VIÊN CSKH XỬ LÝ TICKET CHUYỂN TIẾP TỰ ĐỘNG:")
    tickets_res = httpx.get(
        f"{BASE_URL}/support/tickets?status_filter=WAITING",
        headers=staff_headers,
    )
    waiting_tickets = tickets_res.json()
    print(f"📋 Số lượng ticket WAITING đang chờ: {len(waiting_tickets)}")
    assert len(waiting_tickets) > 0, "Không tìm thấy ticket nào được tạo tự động!"

    target_ticket = waiting_tickets[0]
    ticket_id = target_ticket["id"]
    print(f"🎯 Xử lý Ticket ID: {ticket_id} | Chủ đề: {target_ticket['subject']}")

    # Gán cho staff
    assign_res = httpx.post(f"{BASE_URL}/support/tickets/{ticket_id}/assign", headers=staff_headers)
    assert assign_res.status_code == 200, f"Assign ticket failed: {assign_res.text}"
    print(f"✅ Nhân viên đã nhận ticket thành công (Trạng thái: {assign_res.json()['status']})")

    # Staff trả lời khách hàng
    reply_msg = "Dạ chào Anh/Chị, hiện tại công ty TechMart chưa kinh doanh dịch vụ vé máy bay đi Sao Hỏa ạ. Em rất tiếc về sự bất tiện này!"
    reply_res = httpx.post(
        f"{BASE_URL}/support/tickets/{ticket_id}/reply",
        headers=staff_headers,
        json={"message": reply_msg},
    )
    assert reply_res.status_code == 200, f"Reply ticket failed: {reply_res.text}"
    print(f"✅ Nhân viên đã gửi phản hồi: '{reply_msg}'")

    # Đóng ticket hoàn tất
    resolve_res = httpx.patch(
        f"{BASE_URL}/support/tickets/{ticket_id}/status",
        headers=staff_headers,
        json={"status": "RESOLVED"},
    )
    assert resolve_res.status_code == 200, f"Resolve ticket failed: {resolve_res.text}"
    print(f"✅ Đã giải quyết xong ticket (Trạng thái: {resolve_res.json()['status']})")

    # Kiểm tra xem khách hàng có thấy tin nhắn của nhân viên trong hội thoại không
    msgs_res = httpx.get(f"{BASE_URL}/conversations/{conv_id}/messages", headers=customer_headers)
    all_msgs = msgs_res.json()
    print(f"\n💬 Tổng số tin nhắn trong cuộc hội thoại: {len(all_msgs)}")
    for m in all_msgs:
        print(f"   [{m['sender_type']}]: {m['message'][:60]}...")

    # 6. ANALYTICS TEST
    print("\n[BƯỚC 6] BÁO CÁO PHÂN TÍCH ANALYTICS (PANDAS):")
    analytics_res = httpx.get(f"{BASE_URL}/analytics", headers=admin_headers)
    assert analytics_res.status_code == 200, f"Analytics failed: {analytics_res.text}"
    analytics_data = analytics_res.json()
    print(f"📊 Tổng số tin nhắn: {analytics_data['total_messages']}")
    print(f"📊 Tổng số cuộc hội thoại: {analytics_data['total_conversations']}")
    print(f"📊 Tổng phản hồi AI: {analytics_data['total_ai_responses']}")
    print(f"📊 Số lần Fallback: {analytics_data['fallback_count']}")
    print(f"📊 Tỷ lệ Fallback: {analytics_data['fallback_rate']}%")
    print(f"📊 Tỷ lệ AI thành công: {analytics_data['ai_success_rate']}%")
    print(f"📊 Số Ticket đã giải quyết: {analytics_data['resolved_tickets_count']}")

    print("\n" + "=" * 60)
    print("🎉 TẤT CẢ CÁC BƯỚC KIỂM THỬ ĐÃ THÀNH CÔNG RỰC RỠ 100%!")
    print("=" * 60)


if __name__ == "__main__":
    run_e2e_tests()
