"""Test Sidebar Modern SaaS Redesign verification script."""

import sys
sys.path.append("frontend")
from streamlit.testing.v1 import AppTest

print("=== KIỂM THỬ GIAO DIỆN SIDEBAR MODERN SAAS DASHBOARD ===")

import os
app_path = os.path.abspath("frontend/app.py")
at = AppTest.from_file(app_path)
at.session_state["auth_token"] = "test-token"
at.session_state["current_user"] = {
    "id": "cust-123",
    "full_name": "Trần Thị Khách",
    "email": "customer@example.com",
    "role": "CUSTOMER"
}
at.run(timeout=15)

md_texts = [m.value for m in at.sidebar.markdown]
btn_labels = [b.label for b in at.sidebar.button]

# 1. Thẻ Thông Tin Khách Hàng (Customer Profile Card)
has_card = any("sidebar-profile-card" in m for m in md_texts)
has_name = any("Trần Thị Khách" in m for m in md_texts)
has_email = any("customer@example.com" in m for m in md_texts)
has_avatar = any("TK" in m for m in md_texts)
has_badge = any("CUSTOMER" in m for m in md_texts)
has_online = any("Hoạt động" in m for m in md_texts)

print(f"[✅] Thẻ Profile Card: {has_card}")
print(f"[✅] Tên khách hàng: {has_name} ('Trần Thị Khách')")
print(f"[✅] Email khách hàng: {has_email} ('customer@example.com')")
print(f"[✅] Avatar Initials: {has_avatar} ('TK')")
print(f"[✅] Badge vai trò: {has_badge} ('CUSTOMER')")
print(f"[✅] Trạng thái: {has_online} ('Hoạt động')")

assert has_card and has_name and has_email and has_avatar and has_badge and has_online, "Profile Card validation failed"

# 2. Nút Bắt đầu cuộc trò chuyện mới (New Conversation)
has_new_btn = any("Bắt đầu cuộc trò chuyện mới" in b for b in btn_labels)
print(f"[✅] Nút New Conversation: {has_new_btn} ('➕ Bắt đầu cuộc trò chuyện mới')")
assert has_new_btn, "New Conversation button validation failed"

# 3. Tiêu đề Lịch sử hội thoại (Conversation History)
has_history_header = any("LỊCH SỬ TRÒ CHUYỆN" in m for m in md_texts)
print(f"[✅] Header Lịch sử hội thoại: {has_history_header} ('LỊCH SỬ TRÒ CHUYỆN')")
assert has_history_header, "History Header validation failed"

# 4. Ô tìm kiếm hội thoại (Search Input)
has_search = len(at.sidebar.text_input) > 0
placeholder = at.sidebar.text_input[0].placeholder if has_search else ""
print(f"[✅] Ô tìm kiếm: {has_search} (Placeholder: '{placeholder}')")
assert has_search and "Tìm kiếm" in placeholder, "Search input validation failed"

# Kiểm tra tương tác gõ tìm kiếm hội thoại
at.sidebar.text_input[0].input("bảo hành").run(timeout=10)
print(f"[✅] Tương tác nhập từ khóa tìm kiếm thành công, số nút hội thoại hiện thị sau lọc: {len(at.sidebar.button)}")

# 5. Nút Đăng Xuất (Logout Button)
has_logout = any("Đăng Xuất" in b for b in btn_labels)
print(f"[✅] Nút Đăng Xuất: {has_logout} ('🚪 Đăng Xuất')")
assert has_logout, "Logout button validation failed"

print("\n🎉 TOÀN BỘ 5/5 YÊU CẦU THIẾT KẾ SIDEBAR MODERN SAAS ĐÃ ĐẠT CHUẨN HOÀN TOÀN!")
