"""Unit tests for Data Ingestion: DataLoader, TextChunker, and WebScraper SSRF protection"""

import pytest
from app.ai.chunking.text_chunker import TextChunker
from app.ai.loaders.data_loader import DataLoader
from app.ai.loaders.web_scraper import WebScraper
from app.core.exceptions import ValidationException


def test_data_loader_clean_text():
    raw_text = "  Xin chào!   \r\n\r\n\r\n  Đây là hệ thống hỗ trợ khách hàng tự động.   \t  \n\n\nKết thúc.  "
    cleaned = DataLoader.clean_text(raw_text)

    # Khoảng trắng dư thừa được loại bỏ
    assert "   " not in cleaned
    assert "\r" not in cleaned
    # Bảo toàn câu và đoạn
    assert "Xin chào!" in cleaned
    assert "Đây là hệ thống hỗ trợ khách hàng tự động." in cleaned
    assert "Kết thúc." in cleaned


def test_data_loader_sha256():
    data1 = b"Noi dung tai lieu so 1"
    data2 = b"Noi dung tai lieu so 1"
    data3 = b"Noi dung tai lieu so 2"

    hash1 = DataLoader.compute_sha256(data1)
    hash2 = DataLoader.compute_sha256(data2)
    hash3 = DataLoader.compute_sha256(data3)

    assert hash1 == hash2
    assert hash1 != hash3
    assert len(hash1) == 64


def test_data_loader_empty_content():
    loader = DataLoader()
    with pytest.raises(ValidationException):
        loader.extract_text(b"", "txt")


def test_text_chunker_basic():
    chunker = TextChunker(chunk_size=100, chunk_overlap=20)
    text = (
        "Chính sách hoàn tiền của công ty quy định: "
        "Khách hàng có quyền yêu cầu hoàn tiền trong vòng 30 ngày kể từ ngày mua hàng. "
        "Sản phẩm phải còn nguyên tem mác và hóa đơn mua hàng hợp lệ. "
        "Nhân viên CSKH sẽ xử lý yêu cầu hoàn tiền trong vòng 24 giờ làm việc."
    )

    chunks = chunker.split_text(text, source_name="chinh_sach.txt")

    assert len(chunks) > 0
    for chunk in chunks:
        assert len(chunk.content) <= 150  # chấp nhận kích thước phân đoạn theo câu
        assert chunk.token_count > 0
        assert chunk.metadata["source"] == "chinh_sach.txt"
        assert chunk.chunk_index is not None


def test_text_chunker_overlap_validation():
    with pytest.raises(ValidationException):
        # overlap >= chunk_size phải báo lỗi
        TextChunker(chunk_size=100, chunk_overlap=120)


def test_web_scraper_ssrf_protection():
    # 1. URL rỗng
    with pytest.raises(ValidationException):
        WebScraper.validate_and_protect_ssrf("")

    # 2. Giao thức không an toàn (ftp, file)
    with pytest.raises(ValidationException):
        WebScraper.validate_and_protect_ssrf("ftp://example.com")

    # 3. Localhost / Loopback
    with pytest.raises(ValidationException):
        WebScraper.validate_and_protect_ssrf("http://localhost:8000")

    with pytest.raises(ValidationException):
        WebScraper.validate_and_protect_ssrf("http://127.0.0.1:9000")

    # 4. Hostname trỏ về private IP (ví dụ host.docker.internal)
    with pytest.raises(ValidationException):
        WebScraper.validate_and_protect_ssrf("http://host.docker.internal/secret")

