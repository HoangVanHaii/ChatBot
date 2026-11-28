import httpx
import time
import sys

BASE_URL = 'http://localhost:8000/api/v1'

print("=== 1. ĐĂNG NHẬP ADMIN ===")
login_res = httpx.post(f"{BASE_URL}/auth/login", json={"email": "admin@example.com", "password": "Admin@123456"})
if login_res.status_code != 200:
    print("Lỗi đăng nhập admin:", login_res.text)
    sys.exit(1)
admin_token = login_res.json()["access_token"]
admin_headers = {"Authorization": f"Bearer {admin_token}"}
print("✅ Đăng nhập Admin thành công!")

print("\n=== 2. CHUẨN BỊ FILE TEST UPLOAD ===")
test_filename = "chinh_sach_khuyen_mai_summer2026.txt"
test_content = """CHÍNH SÁCH KHUYẾN MÃI MÙA HÈ 2026 - TECHMART
1. CHƯƠNG TRÌNH 'RỰC RỠ MÙA HÈ - SALE KHỦNG':
- Thời gian áp dụng: Từ ngày 01/06/2026 đến hết ngày 31/08/2026.
- Giảm giá trực tiếp 20% cho tất cả phụ kiện công nghệ (tai nghe, bàn phím, chuột gaming, sạc dự phòng) khi áp dụng mã voucher SUMMER2026.
- Tặng kèm túi chống sốc cao cấp TechMart cho đơn hàng laptop trị giá trên 15.000.000 VNĐ.

2. ĐIỀU KIỆN ÁP DỤNG VOUCHER SUMMER2026:
- Mỗi khách hàng được áp dụng mã voucher SUMMER2026 tối đa 02 lần trong suốt thời gian diễn ra chương trình.
- Không áp dụng đồng thời với các voucher sinh nhật hoặc chính sách chiết khấu hội viên Kim Cương.
- Áp dụng cho cả hình thức mua sắm online trên website và mua trực tiếp tại tất cả showroom trên toàn quốc.
"""

files = {"file": (test_filename, test_content.encode("utf-8"), "text/plain")}
data = {"category": "Khuyến mãi"}

print("\n=== 3. GỬI REQUEST POST /api/v1/documents/upload ===")
upload_res = httpx.post(f"{BASE_URL}/documents/upload", headers=admin_headers, files=files, data=data)
print("HTTP Status Code:", upload_res.status_code)
print("Response JSON:", upload_res.json())

if upload_res.status_code != 202:
    print("❌ Upload thất bại!")
    sys.exit(1)

doc_id = upload_res.json()["document_id"]
print(f"✅ Tài liệu đã được tiếp nhận! Document ID: {doc_id}")

print("\n=== 4. THEO DÕI TIẾN TRÌNH INGESTION (BACKGROUND PIPELINE) ===")
max_retries = 20
for i in range(max_retries):
    time.sleep(2)
    status_res = httpx.get(f"{BASE_URL}/documents/{doc_id}/status", headers=admin_headers)
    st = status_res.json()
    status_str = st.get("processing_status")
    chunk_count = st.get("chunk_count", 0)
    print(f"Lần kiểm tra {i+1}: Trạng thái = {status_str} | Số Chunks = {chunk_count}")
    if status_str == "COMPLETED":
        print("🎉 Pipeline xử lý tài liệu HOÀN TẤT THÀNH CÔNG!")
        break
    elif status_str == "FAILED":
        print("❌ Pipeline thất bại. Lỗi:", st.get("error_message"))
        sys.exit(1)

print("\n=== 5. KIỂM TRA TRUY VẤN RAG VỚI TÀI LIỆU VỪA UPLOAD ===")
c_login = httpx.post(f"{BASE_URL}/auth/login", json={"email": "customer@example.com", "password": "Customer@123456"}).json()
cust_token = c_login["access_token"]
cust_headers = {"Authorization": f"Bearer {cust_token}"}

q = "Mã voucher SUMMER2026 được giảm bao nhiêu phần trăm và áp dụng cho những mặt hàng nào?"
print(f"Khách hàng hỏi: '{q}'")
chat_res = httpx.post(f"{BASE_URL}/chat", headers=cust_headers, json={"message": q}, timeout=60).json()

print("\n--- AI Trả lời ---")
print(chat_res.get("answer"))
print("\nIs Fallback:", chat_res.get("is_fallback"))
print("Nguồn trích dẫn:", [s["filename"] for s in chat_res.get("sources", [])])
print("Similarity Score:", [s["similarity_score"] for s in chat_res.get("sources", [])])

