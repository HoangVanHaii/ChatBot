import fitz  # PyMuPDF
import httpx
import time
import sys

# Tạo 1 file PDF mới để test upload PDF
doc = fitz.open()
page = doc.new_page()
text = """CHINH SACH THUC TAP SINH VA TUYEN DUNG TECHMART 2026
1. QUYEN LOI THUC TAP SINH:
- Tro cap thuc tap hang thang: 6.000.000 VND / thang.
- Ho tro dau moc thuc tap va bao cao tot nghiep.
- Duoc tham gia truc tiep vao cac du an AI va he thong RAG thuc te.

2. YEU CAU UNG VIEN:
- Sinh vien nam cuoi hoac moi tot nghiep chuyen nganh CNTT, Khoa hoc May tinh.
- Co kien thuc nen tang ve Python, FastAPI va PostgreSQL.
"""
page.insert_text((50, 72), text, fontsize=11)
pdf_bytes = doc.tobytes()
doc.close()

print(f"📄 Tạo file PDF test thành công! Dung lượng: {len(pdf_bytes)} bytes")

BASE_URL = "http://localhost:8000/api/v1"
login = httpx.post(f"{BASE_URL}/auth/login", json={"email": "admin@example.com", "password": "Admin@123456"}).json()
headers = {"Authorization": "Bearer " + login["access_token"]}

files = {"file": ("chinh_sach_thuc_tap_2026.pdf", pdf_bytes, "application/pdf")}
res = httpx.post(f"{BASE_URL}/documents/upload", headers=headers, files=files, data={"category": "Tuyển dụng"})
print("📤 Upload PDF status code:", res.status_code)
if res.status_code != 202:
    print("Upload PDF thất bại:", res.text)
    sys.exit(1)

doc_id = res.json()["document_id"]
print("Document ID:", doc_id)

for i in range(15):
    time.sleep(2)
    st = httpx.get(f"{BASE_URL}/documents/{doc_id}/status", headers=headers).json()
    status_str = st.get("processing_status")
    chunks = st.get("chunks_count", 0)
    print(f"Kiểm tra {i+1}: Trạng thái = {status_str} | Số Chunks = {chunks}")
    if status_str == "COMPLETED":
        print("🎉 PDF Ingestion COMPLETED thành công!")
        break
    elif status_str == "FAILED":
        print("❌ Lỗi xử lý:", st.get("error_message"))
        sys.exit(1)

# Kiểm tra hỏi đáp RAG với file PDF vừa upload
c_login = httpx.post(f"{BASE_URL}/auth/login", json={"email": "customer@example.com", "password": "Customer@123456"}).json()
c_headers = {"Authorization": "Bearer " + c_login["access_token"]}
q = "Trợ cấp thực tập sinh hàng tháng tại TechMart là bao nhiêu tiền?"
print(f"\n❓ Khách hàng hỏi: '{q}'")
chat_res = httpx.post(f"{BASE_URL}/chat", headers=c_headers, json={"message": q}, timeout=60).json()
print("\n🤖 AI Trả lời:")
print(chat_res.get("answer"))
print("\nIs Fallback:", chat_res.get("is_fallback"))
print("Nguồn trích dẫn:", [s["filename"] for s in chat_res.get("sources", [])])

