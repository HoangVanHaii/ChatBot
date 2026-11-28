"""Master Verification Test Suite: Complete System, All APIs, All UI Interfaces, All Roles
AI Customer Support Agent (RAG Architecture)
"""

import json
import sys
import time
import uuid
import httpx
import docx
from streamlit.testing.v1 import AppTest

BASE_URL = "http://localhost:8000/api/v1"
HEALTH_URL = "http://localhost:8000/health"
DOCS_URL = "http://localhost:8000/docs"
OPENAPI_URL = "http://localhost:8000/openapi.json"

test_results = []

def record(category: str, name: str, passed: bool, info: str = ""):
    tag = "✅ PASS" if passed else "❌ FAIL"
    test_results.append({"category": category, "name": name, "passed": passed, "info": info})
    print(f"[{tag}] {category} -> {name}")
    if info:
        print(f"       Chi tiết: {info}")

print("=" * 85)
print("🚀 BẮT ĐẦU KIỂM THỬ TOÀN BỘ HỆ THỐNG: MỌI API, MỌI GIAO DIỆN UI, MỌI VAI TRÒ (MASTER E2E)")
print("=" * 85)

# ==============================================================================
# BLOCK 1: HẠ TẦNG & TỔNG THỂ HỆ THỐNG (HEALTH, OPENAPI, SWAGGER)
# ==============================================================================
print("\n[BLOCK 1] KIỂM TRA HẠ TẦNG, DATABASE VÀ TÀI LIỆU API")

with httpx.Client(timeout=10.0) as client:
    # 1.1 Health endpoint
    try:
        r = client.get(HEALTH_URL)
        record("Infra", "GET /health (Backend & PostgreSQL)", r.status_code == 200 and r.json().get("status") == "healthy", f"Status: {r.status_code}, DB: {r.json().get('database')}")
    except Exception as e:
        record("Infra", "GET /health", False, str(e))

    # 1.2 Swagger UI
    try:
        r_docs = client.get(DOCS_URL)
        record("Infra", "GET /docs (Swagger UI Documentation)", r_docs.status_code == 200, f"Status: {r_docs.status_code}")
    except Exception as e:
        record("Infra", "GET /docs", False, str(e))

    # 1.3 OpenAPI JSON Schema
    try:
        r_openapi = client.get(OPENAPI_URL)
        record("Infra", "GET /openapi.json (OpenAPI 3.1 Schema Spec)", r_openapi.status_code == 200 and "paths" in r_openapi.json(), f"Total Paths: {len(r_openapi.json().get('paths', {}))}")
    except Exception as e:
        record("Infra", "GET /openapi.json", False, str(e))

# ==============================================================================
# BLOCK 2: TOÀN BỘ CÁC API AUTHENTICATION & USERS (7 APIS)
# ==============================================================================
print("\n[BLOCK 2] KIỂM TRA TOÀN BỘ CÁC API AUTHENTICATION & USER MANAGEMENT")

admin_token, staff_token, customer_token = None, None, None
new_user_id = None

with httpx.Client(timeout=15.0) as client:
    # 2.1 POST /auth/login - Admin
    r_admin = client.post(f"{BASE_URL}/auth/login", json={"email": "admin@example.com", "password": "Admin@123456"})
    if r_admin.status_code == 200:
        admin_token = r_admin.json()["access_token"]
        record("API Auth", "POST /auth/login (Admin Login)", True, "Nhận JWT Token vai trò ADMIN")
    else:
        record("API Auth", "POST /auth/login (Admin)", False, r_admin.text)

    # 2.2 POST /auth/login - Staff
    r_staff = client.post(f"{BASE_URL}/auth/login", json={"email": "staff@example.com", "password": "Staff@123456"})
    if r_staff.status_code == 200:
        staff_token = r_staff.json()["access_token"]
        record("API Auth", "POST /auth/login (Staff Login)", True, "Nhận JWT Token vai trò SUPPORT_STAFF")
    else:
        record("API Auth", "POST /auth/login (Staff)", False, r_staff.text)

    # 2.3 POST /auth/login - Customer
    r_cust = client.post(f"{BASE_URL}/auth/login", json={"email": "customer@example.com", "password": "Customer@123456"})
    if r_cust.status_code == 200:
        customer_token = r_cust.json()["access_token"]
        record("API Auth", "POST /auth/login (Customer Login)", True, "Nhận JWT Token vai trò CUSTOMER")
    else:
        record("API Auth", "POST /auth/login (Customer)", False, r_cust.text)

    # 2.4 GET /auth/me
    r_me = client.get(f"{BASE_URL}/auth/me", headers={"Authorization": f"Bearer {admin_token}"})
    record("API Auth", "GET /auth/me (User Profile)", r_me.status_code == 200 and r_me.json().get("email") == "admin@example.com", f"User: {r_me.json().get('full_name')}")

    # 2.5 POST /auth/register - Khách hàng mới
    rand_email = f"cust_{uuid.uuid4().hex[:6]}@example.com"
    r_reg = client.post(f"{BASE_URL}/auth/register", json={"email": rand_email, "full_name": "Test Customer", "password": "Customer@123"})
    record("API Auth", "POST /auth/register (Customer Registration)", r_reg.status_code == 201, f"Registered: {rand_email}")

    # 2.6 GET /users (Admin Only)
    r_users = client.get(f"{BASE_URL}/users", headers={"Authorization": f"Bearer {admin_token}"})
    record("API Users", "GET /users (List all users - Admin)", r_users.status_code == 200 and len(r_users.json()) >= 3, f"Total Users: {len(r_users.json())}")

    # 2.7 POST /users (Admin tạo nhân viên mới)
    staff_rand_email = f"staff_{uuid.uuid4().hex[:6]}@example.com"
    r_create_user = client.post(
        f"{BASE_URL}/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": staff_rand_email, "full_name": "Staff Support Auto", "password": "Staff@123456", "role": "SUPPORT_STAFF"},
    )
    if r_create_user.status_code == 201:
        new_user_id = r_create_user.json()["id"]
        record("API Users", "POST /users (Admin Create Staff)", True, f"Created User ID: {new_user_id}")
    else:
        record("API Users", "POST /users", False, r_create_user.text)

    # 2.8 GET /users/{user_id}
    if new_user_id:
        r_get_u = client.get(f"{BASE_URL}/users/{new_user_id}", headers={"Authorization": f"Bearer {admin_token}"})
        record("API Users", "GET /users/{id} (Get User Detail)", r_get_u.status_code == 200, f"Role: {r_get_u.json().get('role')}")

    # 2.9 PATCH /users/{user_id} (Cập nhật trạng thái / vai trò)
    if new_user_id:
        r_patch_u = client.patch(
            f"{BASE_URL}/users/{new_user_id}",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"full_name": "Staff Support Auto Updated"},
        )
        record("API Users", "PATCH /users/{id} (Update User)", r_patch_u.status_code == 200 and r_patch_u.json().get("full_name") == "Staff Support Auto Updated", "Cập nhật thành công")

# ==============================================================================
# BLOCK 3: TOÀN BỘ CÁC API DOCUMENTS & KNOWLEDGE BASE (6 APIS)
# ==============================================================================
print("\n[BLOCK 3] KIỂM TRA TOÀN BỘ CÁC API QUẢN LÝ TÀI LIỆU & INGESTION")

doc_test_id = None
admin_headers = {"Authorization": f"Bearer {admin_token}"}

with httpx.Client(timeout=30.0) as client:
    # 3.1 GET /documents (Liệt kê tài liệu)
    r_docs_list = client.get(f"{BASE_URL}/documents", headers=admin_headers)
    record("API Docs", "GET /documents (List Knowledge Base Documents)", r_docs_list.status_code == 200, f"Tổng số tài liệu hiện có: {len(r_docs_list.json())}")

    # 3.2 POST /documents/upload (Upload tài liệu kiểm thử)
    test_content = "CHINH SACH HO TRO DOANH NGHIEP TECHMART: Chiet khau them 10% cho don hang doanh nghiep tu 100 trieu.".encode("utf-8")
    r_up = client.post(
        f"{BASE_URL}/documents/upload",
        headers=admin_headers,
        files={"file": ("chinh_sach_doanh_nghiep_test.txt", test_content, "text/plain")},
        data={"category": "Doanh nghiệp"},
    )
    if r_up.status_code == 202:
        doc_test_id = r_up.json()["document_id"]
        record("API Docs", "POST /documents/upload (Upload .txt -> MinIO -> Background)", True, f"Doc ID: {doc_test_id}")
    else:
        record("API Docs", "POST /documents/upload", False, r_up.text)

    # 3.3 GET /documents/{id}/status (Theo dõi tiến trình lập chỉ mục)
    if doc_test_id:
        ingested = False
        for _ in range(12):
            time.sleep(2)
            st_check = client.get(f"{BASE_URL}/documents/{doc_test_id}/status", headers=admin_headers).json()
            if st_check.get("processing_status") == "COMPLETED":
                ingested = True
                record("API Docs", "GET /documents/{id}/status (Background Pipeline Status)", True, f"Trạng thái: COMPLETED | Chunks: {st_check.get('chunks_count')}")
                break
        if not ingested:
            record("API Docs", "GET /documents/{id}/status", False, "Quá thời gian xử lý")

    # 3.4 GET /documents/{id} (Chi tiết tài liệu)
    if doc_test_id:
        r_doc_detail = client.get(f"{BASE_URL}/documents/{doc_test_id}", headers=admin_headers)
        record("API Docs", "GET /documents/{id} (Document Details & Chunks Count)", r_doc_detail.status_code == 200, f"Chunks: {r_doc_detail.json().get('chunks_count')}")

    # 3.5 POST /documents/scrape (Cào dữ liệu FAQ website an toàn)
    r_scrape = client.post(
        f"{BASE_URL}/documents/scrape",
        headers=admin_headers,
        json={"url": "https://httpbin.org/html", "category": "FAQ Test"},
    )
    record("API Docs", "POST /documents/scrape (Web Scraper Ingestion)", r_scrape.status_code in [202, 409], f"Response Status: {r_scrape.status_code}")

    # 3.6 DELETE /documents/{id} (Xóa đồng bộ 3 tầng)
    if doc_test_id:
        r_del_doc = client.delete(f"{BASE_URL}/documents/{doc_test_id}", headers=admin_headers)
        record("API Docs", "DELETE /documents/{id} (3-Tier Synchronous Deletion)", r_del_doc.status_code == 200, "Xóa FAISS + MinIO + PostgreSQL thành công")

# ==============================================================================
# BLOCK 4: TOÀN BỘ CÁC API CHAT & CONVERSATIONS (6 APIS)
# ==============================================================================
print("\n[BLOCK 4] KIỂM TRA TOÀN BỘ CÁC API CHAT & CONVERSATIONS")

conv_test_id = None
cust_headers = {"Authorization": f"Bearer {customer_token}"}

with httpx.Client(timeout=45.0) as client:
    # 4.1 POST /conversations (Tạo phiên hội thoại mới)
    r_conv = client.post(f"{BASE_URL}/conversations", headers=cust_headers, json={"title": "Hội thoại kiểm thử toàn diện"})
    if r_conv.status_code == 201:
        conv_test_id = r_conv.json()["id"]
        record("API Chat", "POST /conversations (Create Conversation)", True, f"Conv ID: {conv_test_id}")
    else:
        record("API Chat", "POST /conversations", False, r_conv.text)

    # 4.2 GET /conversations (Liệt kê danh sách hội thoại)
    r_list_conv = client.get(f"{BASE_URL}/conversations", headers=cust_headers)
    record("API Chat", "GET /conversations (List Conversations)", r_list_conv.status_code == 200 and len(r_list_conv.json()) > 0, f"Tổng số phiên: {len(r_list_conv.json())}")

    # 4.3 GET /conversations/{id} (Chi tiết hội thoại)
    if conv_test_id:
        r_get_c = client.get(f"{BASE_URL}/conversations/{conv_test_id}", headers=cust_headers)
        record("API Chat", "GET /conversations/{id} (Get Conversation)", r_get_c.status_code == 200, f"Title: {r_get_c.json().get('title')}")

    # 4.4 PATCH /conversations/{id} (Cập nhật tiêu đề hội thoại)
    if conv_test_id:
        r_patch_c = client.patch(f"{BASE_URL}/conversations/{conv_test_id}", headers=cust_headers, json={"title": "Hội thoại đã cập nhật"})
        record("API Chat", "PATCH /conversations/{id} (Update Conversation)", r_patch_c.status_code == 200 and r_patch_c.json().get("title") == "Hội thoại đã cập nhật", "Đổi tiêu đề thành công")

    # 4.5 POST /chat (AI RAG Chat Endpoint)
    r_chat = client.post(
        f"{BASE_URL}/chat",
        headers=cust_headers,
        json={"conversation_id": conv_test_id, "message": "Sản phẩm lỗi thì được đổi trả trong bao nhiêu ngày?"},
    )
    if r_chat.status_code == 200:
        ans_data = r_chat.json()
        record("API Chat", "POST /chat (RAG Chat with Gemini & Citations)", True, f"Trả lời: '{ans_data.get('answer')[:60]}...' | Nguồn: {[s['filename'] for s in ans_data.get('sources', [])]}")
    else:
        record("API Chat", "POST /chat", False, r_chat.text)

    # 4.6 GET /conversations/{id}/messages (Lịch sử tin nhắn)
    if conv_test_id:
        r_msgs = client.get(f"{BASE_URL}/conversations/{conv_test_id}/messages", headers=cust_headers)
        record("API Chat", "GET /conversations/{id}/messages (Chat History)", r_msgs.status_code == 200 and len(r_msgs.json()) >= 2, f"Số tin nhắn trong hội thoại: {len(r_msgs.json())}")

# ==============================================================================
# BLOCK 5: TOÀN BỘ CÁC API SUPPORT TICKETS & ANALYTICS (7 APIS)
# ==============================================================================
print("\n[BLOCK 5] KIỂM TRA TOÀN BỘ CÁC API SUPPORT TICKETS & ANALYTICS")

staff_headers = {"Authorization": f"Bearer {staff_token}"}
test_ticket_id = None

with httpx.Client(timeout=20.0) as client:
    # 5.0 Chuẩn bị cuộc hội thoại riêng cho Support Ticket
    r_t_conv = client.post(
        f"{BASE_URL}/conversations",
        headers=cust_headers,
        json={"title": "Hội thoại tư vấn hỗ trợ trực tiếp"},
    )
    ticket_conv_id = r_t_conv.json()["id"] if r_t_conv.status_code == 201 else conv_test_id

    # 5.1 POST /support/tickets (Khách hàng chủ động tạo ticket thủ công)
    r_new_ticket = client.post(
        f"{BASE_URL}/support/tickets",
        headers=cust_headers,
        json={"conversation_id": ticket_conv_id, "subject": "Cần hỗ trợ thanh toán", "description": "Khách hàng không rõ cổng thanh toán."},
    )
    if r_new_ticket.status_code == 201:
        test_ticket_id = r_new_ticket.json()["id"]
        record("API Support", "POST /support/tickets (Manual Ticket Creation)", True, f"Ticket ID: {test_ticket_id}")
    else:
        record("API Support", "POST /support/tickets", False, r_new_ticket.text)

    # 5.2 GET /support/tickets (Liệt kê danh sách Ticket)
    r_list_tickets = client.get(f"{BASE_URL}/support/tickets", headers=staff_headers)
    record("API Support", "GET /support/tickets (List Support Tickets)", r_list_tickets.status_code == 200 and len(r_list_tickets.json()) > 0, f"Tổng tickets: {len(r_list_tickets.json())}")

    # 5.3 GET /support/tickets/{id} (Chi tiết ticket)
    if test_ticket_id:
        r_get_ticket = client.get(f"{BASE_URL}/support/tickets/{test_ticket_id}", headers=staff_headers)
        record("API Support", "GET /support/tickets/{id} (Get Ticket Detail)", r_get_ticket.status_code == 200, f"Status: {r_get_ticket.json().get('status')}")

    # 5.4 POST /support/tickets/{id}/assign (Nhân viên nhận xử lý)
    if test_ticket_id:
        r_assign = client.post(f"{BASE_URL}/support/tickets/{test_ticket_id}/assign", headers=staff_headers)
        record("API Support", "POST /support/tickets/{id}/assign (Staff Assign Ticket)", r_assign.status_code == 200 and r_assign.json().get("status") == "IN_PROGRESS", "Gán cho nhân viên thành công")

    # 5.5 POST /support/tickets/{id}/reply (Nhân viên trả lời khách hàng)
    if test_ticket_id:
        r_reply = client.post(
            f"{BASE_URL}/support/tickets/{test_ticket_id}/reply",
            headers=staff_headers,
            json={"message": "Dạ em hỗ trợ anh chị thanh toán ngay đây ạ!"},
        )
        record("API Support", "POST /support/tickets/{id}/reply (Staff Reply Message)", r_reply.status_code == 200, "Tin nhắn STAFF lưu vào chat_history")

    # 5.6 WebSocket Real-time Broadcast khi Nhân viên CSKH phản hồi
    if test_ticket_id and ticket_conv_id:
        try:
            from websockets.sync.client import connect as ws_connect
            ws_url = f"ws://localhost:8000/api/v1/ws/chat/{ticket_conv_id}?token={customer_token}"
            with ws_connect(ws_url, timeout=5) as ws:
                init_msg = json.loads(ws.recv())
                # Nhân viên gửi tin nhắn phản hồi tiếp theo
                ws_test_reply = "Dạ em đã kiểm tra xong, đơn hàng của mình đã được xử lý thành công rồi ạ!"
                r_ws_reply = client.post(
                    f"{BASE_URL}/support/tickets/{test_ticket_id}/reply",
                    headers=staff_headers,
                    json={"message": ws_test_reply},
                )
                ws_event_msg = json.loads(ws.recv())
                is_ws_valid = (
                    ws_event_msg.get("event") == "staff_reply"
                    and ws_event_msg.get("sender_type") == "STAFF"
                    and ws_event_msg.get("message") == ws_test_reply
                )
                record("WebSocket Realtime", "WS /ws/chat/{id} (Push tin nhắn Staff qua WebSocket)", is_ws_valid, f"Nhận event '{ws_event_msg.get('event')}' tức thời: '{ws_event_msg.get('message')[:40]}...'")
        except Exception as ws_err:
            record("WebSocket Realtime", "WS /ws/chat/{id} (Push tin nhắn Staff qua WebSocket)", False, str(ws_err))

    # 5.7 PATCH /support/tickets/{id}/status (Đóng ticket RESOLVED)
    if test_ticket_id:
        r_status = client.patch(
            f"{BASE_URL}/support/tickets/{test_ticket_id}/status",
            headers=staff_headers,
            json={"status": "RESOLVED"},
        )
        record("API Support", "PATCH /support/tickets/{id}/status (Resolve Ticket)", r_status.status_code == 200 and r_status.json().get("status") == "RESOLVED", "Đóng ticket thành công")

    # 5.8 GET /analytics (Thống kê KPI hiệu năng qua Pandas)
    r_ana = client.get(f"{BASE_URL}/analytics", headers=admin_headers)
    if r_ana.status_code == 200:
        a_json = r_ana.json()
        fb_rate = a_json.get("fallback_rate", 0.0) or 0.0
        record("API Analytics", "GET /analytics (Pandas Analytics & KPI Engine)", True, f"Hội thoại: {a_json.get('total_conversations')} | Tỷ lệ Fallback: {fb_rate:.1f}%")
    else:
        record("API Analytics", "GET /analytics", False, r_ana.text)

import pathlib
PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
APP_PY_PATH = str(PROJECT_ROOT / "frontend" / "app.py")

# ==============================================================================
# BLOCK 6: TOÀN BỘ GIAO DIỆN STREAMLIT HEADLESS (APPTEST)
# ==============================================================================
print("\n[BLOCK 6] KIỂM THỬ TẤT CẢ GIAO DIỆN FRONTEND STREAMLIT (HEADLESS APPTEST)")

# 6.1 Giao diện Đăng Nhập & Đăng Ký (Unauthenticated)
try:
    at_auth = AppTest.from_file(APP_PY_PATH)
    at_auth.run(timeout=15)
    tab_labels = [t.label for t in at_auth.tabs]
    has_login_tab = any("Đăng Nhập" in l for l in tab_labels)
    has_reg_tab = any("Đăng Ký" in l for l in tab_labels)
    record("UI Frontend", "Màn hình Đăng Nhập / Đăng Ký (Tab Forms & Inputs)", has_login_tab and has_reg_tab, f"Tabs: {tab_labels}")
except Exception as e:
    record("UI Frontend", "Màn hình Đăng Nhập / Đăng Ký", False, str(e))

# 6.2 Giao diện Giữ phiên (Session Persistence qua Query Params)
try:
    at_persist = AppTest.from_file(APP_PY_PATH)
    at_persist.query_params["token"] = admin_token
    at_persist.run(timeout=15)
    # Kiểm tra xem có nhận diện tự động Admin không
    admin_recognized = "Admin Dashboard" in [t.label for t in at_persist.tabs] or any("Admin" in str(m.value) for m in at_persist.sidebar.caption)
    record("UI Frontend", "Cơ chế giữ phiên F5 tự động qua Query Params", admin_recognized, "Tự động khôi phục phiên từ URL Token")
except Exception as e:
    record("UI Frontend", "Cơ chế giữ phiên F5", False, str(e))

# 6.3 Giao diện Khách hàng (Customer Chat Interface)
try:
    at_cust = AppTest.from_file(APP_PY_PATH)
    at_cust.session_state["auth_token"] = customer_token
    at_cust.session_state["current_user"] = {"id": str(uuid.uuid4()), "full_name": "Khách Hàng Demo", "email": "customer@example.com", "role": "CUSTOMER"}
    at_cust.run(timeout=15)
    has_chat_input = len(at_cust.chat_input) > 0
    has_support_button = any("CSKH" in b.label for b in at_cust.button)
    record("UI Frontend", "Giao diện Khách hàng (Chat Message, Input & Nút CSKH)", has_chat_input and has_support_button, f"Chat inputs: {len(at_cust.chat_input)}, Nút CSKH: {has_support_button}")
except Exception as e:
    record("UI Frontend", "Giao diện Khách hàng", False, str(e))

# 6.4 Giao diện Quản trị viên (Admin Dashboard - 3 Tabs)
try:
    at_admin = AppTest.from_file(APP_PY_PATH)
    at_admin.session_state["auth_token"] = admin_token
    at_admin.session_state["current_user"] = {"id": str(uuid.uuid4()), "full_name": "Quản Trị Viên Demo", "email": "admin@example.com", "role": "ADMIN"}
    at_admin.run(timeout=15)
    admin_tabs = [t.label for t in at_admin.tabs]
    has_analytics_tab = any("Tổng Quan" in t for t in admin_tabs)
    has_kb_tab = any("Tri Thức" in t for t in admin_tabs)
    has_users_tab = any("Người Dùng" in t for t in admin_tabs)
    record("UI Frontend", "Giao diện Quản trị viên (Analytics + KB + User Management)", has_analytics_tab and has_kb_tab and has_users_tab, f"Tabs: {admin_tabs}")
except Exception as e:
    record("UI Frontend", "Giao diện Quản trị viên", False, str(e))

# 6.5 Giao diện Nhân viên CSKH (Support Staff Dashboard)
try:
    at_staff = AppTest.from_file(APP_PY_PATH)
    at_staff.session_state["auth_token"] = staff_token
    at_staff.session_state["current_user"] = {"id": str(uuid.uuid4()), "full_name": "Nhân Viên Demo", "email": "staff@example.com", "role": "SUPPORT_STAFF"}
    at_staff.run(timeout=15)
    has_staff_sidebar = any("SUPPORT_STAFF" in str(c.value) or "Support Staff" in str(c.value) for c in at_staff.sidebar.caption)
    record("UI Frontend", "Giao diện Nhân viên CSKH (Ticket Management & Reply Pane)", has_staff_sidebar, "Dashboard CSKH render thành công")
except Exception as e:
    record("UI Frontend", "Giao diện Nhân viên CSKH", False, str(e))

# ==============================================================================
# BLOCK 7: BẢO MẬT & XỬ LÝ LỖI (SECURITY, SSRF, XSS, RBAC, WRONG FORMATS)
# ==============================================================================
print("\n[BLOCK 7] KIỂM TRA BẢO MẬT & PHẢN HỒI LỖI TIẾNG VIỆT CHUẨN XÁC")

with httpx.Client(timeout=10.0) as client:
    # 7.1 Sai mật khẩu
    r_err_login = client.post(f"{BASE_URL}/auth/login", json={"email": "admin@example.com", "password": "WrongPassword"})
    record("Security", "Chặn sai mật khẩu (401 Unauthorized)", r_err_login.status_code == 401, r_err_login.json().get("error", {}).get("message", ""))

    # 7.2 Đăng ký trùng email
    r_err_dup = client.post(f"{BASE_URL}/auth/register", json={"email": "admin@example.com", "full_name": "Fake Admin", "password": "AdminPassword"})
    record("Security", "Chặn trùng email (409 Conflict)", r_err_dup.status_code == 409, r_err_dup.json().get("error", {}).get("message", ""))

    # 7.3 Chặn upload định dạng nguy hiểm
    r_err_file = client.post(
        f"{BASE_URL}/documents/upload",
        headers=admin_headers,
        files={"file": ("virus.exe", b"malicious content", "application/octet-stream")},
    )
    record("Security", "Chặn tải file độc hại .exe (422 Unprocessable)", r_err_file.status_code == 422, r_err_file.json().get("error", {}).get("message", ""))

    # 7.4 Chặn SSRF cào URL nội bộ
    r_err_ssrf = client.post(
        f"{BASE_URL}/documents/scrape",
        headers=admin_headers,
        json={"url": "http://127.0.0.1:8000/internal-data", "category": "FAQ"},
    )
    record("Security", "Chặn tấn công SSRF vào IP nội bộ (422 Blocked)", r_err_ssrf.status_code == 422, r_err_ssrf.json().get("error", {}).get("message", ""))

    # 7.5 Chặn phân quyền RBAC
    r_err_rbac = client.get(f"{BASE_URL}/users", headers={"Authorization": f"Bearer {customer_token}"})
    record("Security", "Chặn khách hàng truy cập API Quản trị (403 Forbidden)", r_err_rbac.status_code == 403, "Chặn truy cập trái phép thành công")

# ==============================================================================
# TỔNG KẾT
# ==============================================================================
print("\n" + "=" * 85)
total_tests = len(test_results)
passed_tests = sum(1 for r in test_results if r["passed"])
failed_tests = total_tests - passed_tests
pct = (passed_tests / total_tests) * 100 if total_tests > 0 else 0

print(f"📊 KẾT QUẢ KIỂM THỬ MASTER TẤT CẢ THÀNH PHẦN: {passed_tests}/{total_tests} BÀI ĐẠT ({pct:.1f}%)")
print("=" * 85)

if failed_tests > 0:
    print(f"⚠️ Có {failed_tests} bài kiểm thử thất bại!")
    sys.exit(1)
else:
    print("🎉 CHÚC MỪNG: TOÀN BỘ 100% CÁC API, GIAO DIỆN UI, HẠ TẦNG VÀ BẢO MẬT ĐỀU ĐẠT CHUẨN!")
