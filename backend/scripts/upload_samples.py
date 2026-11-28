"""Helper script to upload all sample documents to the Knowledge Base"""

from pathlib import Path
import time
import httpx

BASE_URL = "http://localhost:8000/api/v1"


def upload_samples():
    print("=" * 60)
    print("📤 ĐANG NẠP 4 FILE TRI THỨC VÀO HỆ THỐNG")
    print("=" * 60)

    # 1. Đăng nhập Admin
    login_res = httpx.post(
        f"{BASE_URL}/auth/login",
        json={"email": "admin@example.com", "password": "Admin@123456"},
    )
    if login_res.status_code != 200:
        print(f"❌ Đăng nhập Admin thất bại: {login_res.text}")
        return

    admin_token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    sample_dir = Path("sample_documents")
    files_to_upload = [
        ("chinh_sach_bao_hanh_doi_tra.txt", "Chính sách bảo hành", "text/plain"),
        ("chinh_sach_giao_hang_van_chuyen.docx", "Vận chuyển & Giao nhận", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("huong_dan_thanh_toan_va_tra_gop.pdf", "Thanh toán & Trả góp", "application/pdf"),
        ("faq_tai_khoan_va_thanh_vien.txt", "Tài khoản & Thành viên", "text/plain"),
    ]

    for filename, cat, mime in files_to_upload:
        file_path = sample_dir / filename
        if not file_path.exists():
            print(f"⚠️ Không tìm thấy file {file_path}")
            continue

        content = file_path.read_bytes()
        res = httpx.post(
            f"{BASE_URL}/documents/upload",
            headers=headers,
            files={"file": (filename, content, mime)},
            data={"category": cat},
        )
        if res.status_code == 202:
            print(f"✅ Đã tiếp nhận: {filename} (ID: {res.json().get('document_id')})")
        elif res.status_code == 409:
            print(f"ℹ️ File '{filename}' đã có sẵn trong Knowledge Base.")
        else:
            print(f"❌ Lỗi tải lên '{filename}': {res.status_code} - {res.text}")

    print("\n⏳ Đang chờ hệ thống Background Ingestion xử lý và lập chỉ mục FAISS...")
    time.sleep(6)

    # Kiểm tra danh sách tài liệu
    docs_res = httpx.get(f"{BASE_URL}/documents", headers=headers)
    if docs_res.status_code == 200:
        docs = docs_res.json()
        print("\n📋 DANH SÁCH TÀI LIỆU TRONG KNOWLEDGE BASE:")
        for d in docs:
            print(f"   • {d['original_filename']} | Loại: {d['file_type'].upper()} | Trạng thái: {d['processing_status']} | Chunks: {d.get('chunks_count', 0)}")

    print("=" * 60)
    print("🎉 NẠP TÀI LIỆU MẪU HOÀN TẤT!")
    print("=" * 60)


if __name__ == "__main__":
    upload_samples()

