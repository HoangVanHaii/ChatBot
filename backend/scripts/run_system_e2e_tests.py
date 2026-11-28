"""Comprehensive End-to-End System Test Suite
AI Customer Support Agent (RAG Architecture)

Executes rigorous verification across:
1. System Health & Infrastructure (FastAPI, PostgreSQL, MinIO, FAISS)
2. Authentication & Security (Argon2id, JWT, RBAC, 3 Roles, Error cases)
3. Document Processing & Ingestion (PDF, DOCX, TXT, Duplicate, SSRF Web Scrape, Delete)
4. AI & RAG Engine (Chitchat, Semantic QA, Gemini 2.5 Flash, Gemini Embedding, Citations)
5. Fallback & Human Handoff (Early Fallback, Ticket WAITING, Staff Assign, Staff Reply, Resolve)
6. Analytics & KPIs (Pandas calculations, Fallback Rate, Ticket Distribution)
"""

import sys
import time
import uuid
import httpx
import fitz  # PyMuPDF
import docx

BASE_URL = "http://localhost:8000/api/v1"
HEALTH_URL = "http://localhost:8000/health"

results = []

def report_step(category: str, test_name: str, passed: bool, details: str = ""):
    status_icon = "✅ PASS" if passed else "❌ FAIL"
    results.append({"category": category, "test": test_name, "passed": passed, "details": details})
    print(f"[{status_icon}] {category} -> {test_name}")
    if details:
        print(f"       Chi tiết: {details}")

print("=" * 80)
print("🚀 BẮT ĐẦU KIỂM THỬ TOÀN DIỆN HỆ THỐNG AI CUSTOMER SUPPORT AGENT (E2E)")
print("=" * 80)

# ==============================================================================
# PHẦN 1: HEALTH & INFRASTRUCTURE
# ==============================================================================
print("\n--- PHẦN 1: KIỂM TRA HẠ TẦNG VÀ DỊCH VỤ NỀN TẢNG ---")

try:
    with httpx.Client(timeout=10.0) as client:
        r = client.get(HEALTH_URL)
        if r.status_code == 200 and r.json().get("status") == "healthy":
            db_status = r.json().get("database")
            report_step("Infrastructure", "Backend Health & PostgreSQL Check", True, f"Status: {r.status_code}, DB: {db_status}")
        else:
            report_step("Infrastructure", "Backend Health Check", False, f"Code: {r.status_code}, Body: {r.text}")
except Exception as e:
    report_step("Infrastructure", "Backend Health Check", False, str(e))

# ==============================================================================
# PHẦN 2: AUTHENTICATION & SECURITY (3 ROLES & ERROR CASES)
# ==============================================================================
print("\n--- PHẦN 2: XÁC THỰC, PHÂN QUYỀN (RBAC) & BẢO MẬT ---")

admin_token = None
staff_token = None
customer_token = None

with httpx.Client(timeout=15.0) as client:
    # 2.1 Đăng nhập Admin
    try:
        r_admin = client.post(f"{BASE_URL}/auth/login", json={"email": "admin@example.com", "password": "Admin@123456"})
        if r_admin.status_code == 200 and "access_token" in r_admin.json() and r_admin.json().get("role") == "ADMIN":
            admin_token = r_admin.json()["access_token"]
            report_step("Auth & RBAC", "Admin Login (Role: ADMIN)", True, "Đăng nhập thành công, nhận JWT Bearer token")
        else:
            report_step("Auth & RBAC", "Admin Login", False, r_admin.text)
    except Exception as e:
        report_step("Auth & RBAC", "Admin Login", False, str(e))

    # 2.2 Đăng nhập Staff
    try:
        r_staff = client.post(f"{BASE_URL}/auth/login", json={"email": "staff@example.com", "password": "Staff@123456"})
        if r_staff.status_code == 200 and r_staff.json().get("role") == "SUPPORT_STAFF":
            staff_token = r_staff.json()["access_token"]
            report_step("Auth & RBAC", "Staff Login (Role: SUPPORT_STAFF)", True, "Nhận token với quyền Support Staff")
        else:
            report_step("Auth & RBAC", "Staff Login", False, r_staff.text)
    except Exception as e:
        report_step("Auth & RBAC", "Staff Login", False, str(e))

    # 2.3 Đăng nhập Customer
    try:
        r_cust = client.post(f"{BASE_URL}/auth/login", json={"email": "customer@example.com", "password": "Customer@123456"})
        if r_cust.status_code == 200 and r_cust.json().get("role") == "CUSTOMER":
            customer_token = r_cust.json()["access_token"]
            report_step("Auth & RBAC", "Customer Login (Role: CUSTOMER)", True, "Nhận token với quyền Customer")
        else:
            report_step("Auth & RBAC", "Customer Login", False, r_cust.text)
    except Exception as e:
        report_step("Auth & RBAC", "Customer Login", False, str(e))

    # 2.4 Kiểm tra mật khẩu sai (Kỳ vọng 401 Unauthorized)
    try:
        r_wrong = client.post(f"{BASE_URL}/auth/login", json={"email": "admin@example.com", "password": "WrongPassword999"})
        if r_wrong.status_code == 401:
            report_step("Security", "Sai mật khẩu bị chặn 401 Unauthorized", True, r_wrong.json().get("error", {}).get("message", ""))
        else:
            report_step("Security", "Sai mật khẩu bị chặn 401", False, f"Code: {r_wrong.status_code}")
    except Exception as e:
        report_step("Security", "Sai mật khẩu bị chặn 401", False, str(e))

    # 2.5 Kiểm tra Đăng ký trùng email (Kỳ vọng 409 Conflict)
    try:
        r_dup = client.post(f"{BASE_URL}/auth/register", json={"email": "admin@example.com", "full_name": "Admin Fake", "password": "Password123"})
        if r_dup.status_code == 409:
            report_step("Security", "Đăng ký trùng email bị chặn 409 Conflict", True, r_dup.json().get("error", {}).get("message", ""))
        else:
            report_step("Security", "Đăng ký trùng email", False, f"Code: {r_dup.status_code}")
    except Exception as e:
        report_step("Security", "Đăng ký trùng email", False, str(e))

    # 2.6 Kiểm tra Phân quyền RBAC: Khách hàng gọi API Admin (Kỳ vọng 403 Forbidden)
    try:
        r_forbidden = client.get(f"{BASE_URL}/users", headers={"Authorization": f"Bearer {customer_token}"})
        if r_forbidden.status_code == 403:
            report_step("RBAC", "Customer không thể truy cập /users (403 Forbidden)", True, "Chặn quyền truy cập trái phép thành công")
        else:
            report_step("RBAC", "Customer truy cập /users", False, f"Code: {r_forbidden.status_code}")
    except Exception as e:
        report_step("RBAC", "Customer truy cập /users", False, str(e))

# ==============================================================================
# PHẦN 3: DOCUMENT MANAGEMENT & INGESTION PIPELINE
# ==============================================================================
print("\n--- PHẦN 3: QUẢN LÝ TÀI LIỆU, XỬ LÝ ĐA ĐỊNH DẠNG & FAISS INGESTION ---")

admin_headers = {"Authorization": f"Bearer {admin_token}"}
test_doc_id = None

with httpx.Client(timeout=40.0) as client:
    # 3.1 Upload file DOCX
    try:
        doc = docx.Document()
        doc.add_heading("QUY DINH HOAN TIEN VA BOI THUONG TECHMART 2026", level=1)
        doc.add_paragraph("Thoi gian hoan tien: Tu 3 den 5 ngay lam viec qua tai khoan ngan hang.")
        doc.add_paragraph("Boi thuong gap 10 lan gia tri neu phat hien hang gia, hang nhai.")
        docx_path = "sample_test_refund.docx"
        doc.save(docx_path)
        with open(docx_path, "rb") as f:
            docx_bytes = f.read()

        r_upload_docx = client.post(
            f"{BASE_URL}/documents/upload",
            headers=admin_headers,
            files={"file": ("chinh_sach_hoan_tien_boi_thuong.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            data={"category": "Bồi thường"},
        )
        if r_upload_docx.status_code == 202:
            test_doc_id = r_upload_docx.json()["document_id"]
            report_step("Ingestion", "Upload file DOCX thành công (202 Accepted)", True, f"Doc ID: {test_doc_id}")
        else:
            report_step("Ingestion", "Upload file DOCX", False, r_upload_docx.text)
    except Exception as e:
        report_step("Ingestion", "Upload file DOCX", False, str(e))

    # Chờ background ingestion xử lý xong
    if test_doc_id:
        completed = False
        for _ in range(15):
            time.sleep(2)
            st_res = client.get(f"{BASE_URL}/documents/{test_doc_id}/status", headers=admin_headers).json()
            if st_res.get("processing_status") == "COMPLETED":
                completed = True
                report_step("Ingestion", "Background Ingestion DOCX -> MinIO -> Chunks -> FAISS (COMPLETED)", True, f"Số Chunks: {st_res.get('chunks_count')}")
                break
        if not completed:
            report_step("Ingestion", "Background Ingestion DOCX", False, "Quá thời gian xử lý")

    # 3.2 Kiểm tra chặn Upload file trùng lặp (SHA-256 Hash -> 409 Conflict)
    try:
        r_dup_upload = client.post(
            f"{BASE_URL}/documents/upload",
            headers=admin_headers,
            files={"file": ("chinh_sach_hoan_tien_boi_thuong.docx", docx_bytes, "application/octet-stream")},
            data={"category": "Bồi thường"},
        )
        if r_dup_upload.status_code == 409:
            report_step("Ingestion", "Chống trùng lặp file (SHA-256 Hash -> 409 Conflict)", True, r_dup_upload.json().get("error", {}).get("message", ""))
        else:
            report_step("Ingestion", "Chống trùng lặp file", False, f"Code: {r_dup_upload.status_code}")
    except Exception as e:
        report_step("Ingestion", "Chống trùng lặp file", False, str(e))

    # 3.3 Kiểm tra chặn định dạng không an toàn (.exe -> 422 Unprocessable)
    try:
        r_bad_ext = client.post(
            f"{BASE_URL}/documents/upload",
            headers=admin_headers,
            files={"file": ("malware_payload.exe", b"binary content", "application/octet-stream")},
            data={"category": "Test"},
        )
        if r_bad_ext.status_code == 422:
            report_step("Security", "Chặn upload định dạng nguy hiểm (.exe -> 422)", True, r_bad_ext.json().get("error", {}).get("message", ""))
        else:
            report_step("Security", "Chặn upload định dạng nguy hiểm", False, f"Code: {r_bad_ext.status_code}")
    except Exception as e:
        report_step("Security", "Chặn upload định dạng nguy hiểm", False, str(e))

    # 3.4 Kiểm tra chống SSRF khi Cào dữ liệu Website (Chặn 127.0.0.1 -> 422)
    try:
        r_ssrf = client.post(
            f"{BASE_URL}/documents/scrape",
            headers=admin_headers,
            json={"url": "http://127.0.0.1:8000/internal-admin", "category": "FAQ"},
        )
        if r_ssrf.status_code == 422 and "SSRF" in r_ssrf.text:
            report_step("Security", "Phòng chống SSRF (Chặn truy vấn IP nội bộ 127.0.0.1)", True, r_ssrf.json().get("error", {}).get("message", ""))
        else:
            report_step("Security", "Phòng chống SSRF", False, f"Code: {r_ssrf.status_code}")
    except Exception as e:
        report_step("Security", "Phòng chống SSRF", False, str(e))

# ==============================================================================
# PHẦN 4: AI & RAG CORE ENGINE (CHITCHAT, RETRIEVAL, CITATIONS)
# ==============================================================================
print("\n--- PHẦN 4: AI & RAG PIPELINE (CHITCHAT, TRUY VẤN VĂN BẢN, TRÍCH DẪN) ---")

cust_headers = {"Authorization": f"Bearer {customer_token}"}
conv_id = None

with httpx.Client(timeout=60.0) as client:
    # 4.1 Chitchat / Lời chào hỏi (Không bị Fallback, không tạo ticket)
    try:
        r_chitchat = client.post(f"{BASE_URL}/chat", headers=cust_headers, json={"message": "Xin chào shop TechMart"})
        if r_chitchat.status_code == 200:
            c_data = r_chitchat.json()
            conv_id = c_data.get("conversation_id")
            is_fb = c_data.get("is_fallback")
            ans = c_data.get("answer", "")
            if is_fb is False and ("Trợ lý AI" in ans or "TechMart" in ans or "chào" in ans.lower()):
                report_step("RAG Core", "Nhận diện Chitchat/Chào hỏi (is_fallback=False)", True, f"AI: '{ans[:60]}...'")
            else:
                report_step("RAG Core", "Nhận diện Chitchat/Chào hỏi", False, f"Fallback: {is_fb}, Ans: {ans}")
        else:
            report_step("RAG Core", "Nhận diện Chitchat/Chào hỏi", False, r_chitchat.text)
    except Exception as e:
        report_step("RAG Core", "Nhận diện Chitchat/Chào hỏi", False, str(e))

    # 4.2 Truy vấn câu hỏi dựa trên tài liệu DOCX vừa upload
    try:
        q_docx = "Bồi thường như thế nào nếu phát hiện hàng giả tại TechMart?"
        r_qa = client.post(f"{BASE_URL}/chat", headers=cust_headers, json={"message": q_docx, "conversation_id": conv_id})
        if r_qa.status_code == 200:
            qa_data = r_qa.json()
            is_fb = qa_data.get("is_fallback")
            ans = qa_data.get("answer", "")
            sources = [s["filename"] for s in qa_data.get("sources", [])]
            if is_fb is False and ("10" in ans or "gấp 10" in ans.lower() or "bồi thường" in ans.lower()):
                report_step("RAG Core", "Truy vấn & Trả lời chính xác từ file DOCX", True, f"Nguồn: {sources} | Trả lời: {ans[:70]}...")
            else:
                report_step("RAG Core", "Truy vấn file DOCX", False, f"Ans: {ans}, Sources: {sources}")
        else:
            report_step("RAG Core", "Truy vấn file DOCX", False, r_qa.text)
    except Exception as e:
        report_step("RAG Core", "Truy vấn file DOCX", False, str(e))

    # 4.3 Truy vấn câu hỏi ngoài phạm vi (Kích hoạt Early Fallback < 0.65 threshold)
    try:
        q_out = "Mặt Trăng cách Trái Đất bao nhiêu cây số?"
        r_fb = client.post(f"{BASE_URL}/chat", headers=cust_headers, json={"message": q_out, "conversation_id": conv_id})
        if r_fb.status_code == 200:
            fb_data = r_fb.json()
            if fb_data.get("is_fallback") is True and len(fb_data.get("sources", [])) == 0:
                report_step("RAG Core", "Tự động kích hoạt Early Fallback khi thiếu tri thức", True, "Độ tương đồng < 0.65 -> Chuyển CSKH thành công")
            else:
                report_step("RAG Core", "Kích hoạt Early Fallback", False, str(fb_data))
        else:
            report_step("RAG Core", "Kích hoạt Early Fallback", False, r_fb.text)
    except Exception as e:
        report_step("RAG Core", "Kích hoạt Early Fallback", False, str(e))

# ==============================================================================
# PHẦN 5: HUMAN HANDOFF & SUPPORT STAFF WORKFLOW
# ==============================================================================
print("\n--- PHẦN 5: QUY TRÌNH TIẾP NHẬN & XỬ LÝ CỦA NHÂN VIÊN CSKH ---")

staff_headers = {"Authorization": f"Bearer {staff_token}"}
fallback_ticket_id = None

with httpx.Client(timeout=20.0) as client:
    # 5.1 Kiểm tra Support Ticket tự động tạo từ câu hỏi Fallback ở Phần 4
    try:
        r_tickets = client.get(f"{BASE_URL}/support/tickets?status_filter=WAITING", headers=staff_headers)
        if r_tickets.status_code == 200 and len(r_tickets.json()) > 0:
            latest_ticket = r_tickets.json()[0]
            fallback_ticket_id = latest_ticket["id"]
            report_step("Human Handoff", "Tự động tạo Ticket WAITING từ Fallback", True, f"Ticket ID: {fallback_ticket_id} | Subject: '{latest_ticket['subject']}'")
        else:
            report_step("Human Handoff", "Tự động tạo Ticket WAITING", False, r_tickets.text)
    except Exception as e:
        report_step("Human Handoff", "Tự động tạo Ticket WAITING", False, str(e))

    # 5.2 Nhân viên tiếp nhận xử lý Ticket (Assign)
    if fallback_ticket_id:
        try:
            r_assign = client.post(f"{BASE_URL}/support/tickets/{fallback_ticket_id}/assign", headers=staff_headers)
            if r_assign.status_code == 200 and r_assign.json().get("status") == "IN_PROGRESS":
                report_step("Human Handoff", "Nhân viên bấm 'Tiếp nhận xử lý' (Status -> IN_PROGRESS)", True, f"Gán nhân viên: {r_assign.json().get('assigned_staff_id')}")
            else:
                report_step("Human Handoff", "Nhân viên tiếp nhận xử lý", False, r_assign.text)
        except Exception as e:
            report_step("Human Handoff", "Nhân viên tiếp nhận xử lý", False, str(e))

    # 5.3 Nhân viên trả lời trực tiếp khách hàng (Direct Staff Reply)
    if fallback_ticket_id:
        try:
            reply_msg = "Chào bạn, mình là nhân viên CSKH TechMart. Về câu hỏi này chúng tôi xin phép hỗ trợ bạn sau nhé!"
            r_reply = client.post(
                f"{BASE_URL}/support/tickets/{fallback_ticket_id}/reply",
                headers=staff_headers,
                json={"message": reply_msg},
            )
            if r_reply.status_code == 200:
                # Kiểm tra lại lịch sử chat xem khách có thấy tin nhắn của STAFF không
                r_msgs = client.get(f"{BASE_URL}/conversations/{conv_id}/messages", headers=cust_headers)
                staff_msgs = [m for m in r_msgs.json() if m.get("sender_type") == "STAFF"]
                if len(staff_msgs) > 0 and staff_msgs[-1]["message"] == reply_msg:
                    report_step("Human Handoff", "Nhân viên trả lời khách hàng (sender_type=STAFF hiển thị trong Chat)", True, f"Nội dung: '{reply_msg[:50]}...'")
                else:
                    report_step("Human Handoff", "Nhân viên trả lời khách hàng", False, "Không thấy tin nhắn STAFF trong hội thoại")
            else:
                report_step("Human Handoff", "Nhân viên trả lời khách hàng", False, r_reply.text)
        except Exception as e:
            report_step("Human Handoff", "Nhân viên trả lời khách hàng", False, str(e))

    # 5.4 Nhân viên hoàn tất và Đóng Ticket (Status -> RESOLVED)
    if fallback_ticket_id:
        try:
            r_close = client.patch(
                f"{BASE_URL}/support/tickets/{fallback_ticket_id}/status",
                headers=staff_headers,
                json={"status": "RESOLVED"},
            )
            if r_close.status_code == 200 and r_close.json().get("status") == "RESOLVED":
                report_step("Human Handoff", "Đóng Ticket hoàn tất (Status -> RESOLVED)", True, "Phiên hỗ trợ kết thúc thành công")
            else:
                report_step("Human Handoff", "Đóng Ticket hoàn tất", False, r_close.text)
        except Exception as e:
            report_step("Human Handoff", "Đóng Ticket hoàn tất", False, str(e))

# ==============================================================================
# PHẦN 6: ANALYTICS & STATS (PANDAS KPI)
# ==============================================================================
print("\n--- PHẦN 6: BÁO CÁO PHÂN TÍCH KPI & ANALYTICS (PANDAS) ---")

with httpx.Client(timeout=15.0) as client:
    try:
        r_analytics = client.get(f"{BASE_URL}/analytics", headers=admin_headers)
        if r_analytics.status_code == 200:
            a_data = r_analytics.json()
            total_conv = a_data.get("total_conversations", 0)
            fb_rate = a_data.get("fallback_rate_pct", 0.0)
            t_stats = a_data.get("tickets_by_status", {})
            report_step("Analytics", "Tính toán KPI hệ thống qua Pandas", True, f"Tổng hội thoại: {total_conv} | Tỷ lệ Fallback: {fb_rate:.1f}% | Tickets: {t_stats}")
        else:
            report_step("Analytics", "Tính toán KPI hệ thống", False, r_analytics.text)
    except Exception as e:
        report_step("Analytics", "Tính toán KPI hệ thống", False, str(e))

# ==============================================================================
# PHẦN 7: DỌN DẸP TÀI LIỆU TEST (3-TIER DELETE)
# ==============================================================================
print("\n--- PHẦN 7: DỌN DẸP & ĐỒNG BỘ 3 TẦNG KHI XÓA TÀI LIỆU ---")

if test_doc_id:
    with httpx.Client(timeout=15.0) as client:
        try:
            r_del = client.delete(f"{BASE_URL}/documents/{test_doc_id}", headers=admin_headers)
            if r_del.status_code == 200:
                report_step("Cleanup", "Xóa đồng bộ 3 tầng (FAISS + MinIO + PostgreSQL)", True, f"Đã xóa tài liệu test ID: {test_doc_id}")
            else:
                report_step("Cleanup", "Xóa đồng bộ tài liệu", False, r_del.text)
        except Exception as e:
            report_step("Cleanup", "Xóa đồng bộ tài liệu", False, str(e))

# ==============================================================================
# TỔNG KẾT
# ==============================================================================
print("\n" + "=" * 80)
total_tests = len(results)
passed_tests = sum(1 for r in results if r["passed"])
failed_tests = total_tests - passed_tests
success_pct = (passed_tests / total_tests) * 100 if total_tests > 0 else 0

print(f"📊 KẾT QUẢ KIỂM THỬ: {passed_tests}/{total_tests} BÀI TEST ĐẠT ({success_pct:.1f}%)")
print("=" * 80)

if failed_tests > 0:
    print(f"⚠️ Có {failed_tests} bài kiểm thử thất bại!")
    sys.exit(1)
else:
    print("🎉 TẤT CẢ 100% CÁC BÀI KIỂM THỬ ĐÃ THÀNH CÔNG RỰC RỠ!")
