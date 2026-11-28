"""Document Data Loader Module

Responsible for reading, extracting, and sanitizing text from PDF, DOCX, and TXT files.
Preserves structural content while removing redundant whitespace and noisy characters.
"""

import hashlib
from io import BytesIO
import logging
import re
from typing import Any, Dict, Optional
import docx
import fitz  # PyMuPDF

from app.core.exceptions import ValidationException

logger = logging.getLogger(__name__)


class DataLoader:
    """OOP Component trích xuất và làm sạch nội dung văn bản từ các định dạng tài liệu."""

    @staticmethod
    def compute_sha256(content: bytes) -> str:
        """Tính mã băm SHA-256 của file để kiểm tra trùng lặp (Deduplication)."""
        return hashlib.sha256(content).hexdigest()

    @staticmethod
    def clean_text(text: str) -> str:
        """Làm sạch văn bản bằng biểu thức chính quy (Regex).

        - Loại bỏ ký tự điều khiển vô nghĩa.
        - Chuẩn hóa khoảng trắng dư thừa nhưng bảo toàn dấu ngắt câu và cấu trúc đoạn.
        - Xóa các dòng trống liên tiếp.
        """
        if not text:
            return ""

        # 1. Chuẩn hóa xuống dòng về \n
        cleaned = text.replace("\r\n", "\n").replace("\r", "\n")

        # 2. Loại bỏ các ký tự điều khiển (trừ \n và \t)
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", cleaned)

        # 3. Chuẩn hóa khoảng trắng ngang (spaces, tabs) thành 1 khoảng trắng
        cleaned = re.sub(r"[ \t]+", " ", cleaned)

        # 4. Giảm số lượng dòng trống liên tiếp thành tối đa 2 dòng trống
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

        # 5. Loại bỏ khoảng trắng ở đầu và cuối mỗi dòng
        lines = [line.strip() for line in cleaned.split("\n")]
        cleaned = "\n".join(lines).strip()

        return cleaned

    def load_pdf(self, file_content: bytes) -> str:
        """Đọc và trích xuất toàn bộ text từ file PDF sử dụng PyMuPDF (fitz)."""
        try:
            doc = fitz.open(stream=file_content, filetype="pdf")
            extracted_pages = []
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text("text")
                if text.strip():
                    extracted_pages.append(text.strip())
            doc.close()
            full_text = "\n\n".join(extracted_pages)
            return self.clean_text(full_text)
        except Exception as exc:
            logger.error(f"Lỗi khi đọc file PDF: {exc}")
            raise ValidationException(
                message="Không thể trích xuất văn bản từ file PDF. File có thể bị hỏng hoặc có mật khẩu bảo vệ.",
                details={"error": str(exc)},
            )

    def load_docx(self, file_content: bytes) -> str:
        """Đọc và trích xuất text từ file DOCX sử dụng python-docx."""
        try:
            stream = BytesIO(file_content)
            doc = docx.Document(stream)
            paragraphs = []
            for p in doc.paragraphs:
                if p.text.strip():
                    paragraphs.append(p.text.strip())
            # Trích xuất cả nội dung trong bảng (tables) nếu có
            for table in doc.tables:
                for row in table.rows:
                    row_texts = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_texts:
                        paragraphs.append(" | ".join(row_texts))
            full_text = "\n\n".join(paragraphs)
            return self.clean_text(full_text)
        except Exception as exc:
            logger.error(f"Lỗi khi đọc file DOCX: {exc}")
            raise ValidationException(
                message="Không thể trích xuất văn bản từ file DOCX.",
                details={"error": str(exc)},
            )

    def load_txt(self, file_content: bytes) -> str:
        """Đọc và trích xuất text từ file văn bản thuần TXT (hỗ trợ UTF-8 và fallback)."""
        try:
            try:
                text = file_content.decode("utf-8")
            except UnicodeDecodeError:
                # Fallback sang utf-16 hoặc latin-1
                text = file_content.decode("latin-1")
            return self.clean_text(text)
        except Exception as exc:
            logger.error(f"Lỗi khi giải mã file TXT: {exc}")
            raise ValidationException(
                message="Không thể giải mã định dạng file TXT.",
                details={"error": str(exc)},
            )

    def extract_text(self, file_content: bytes, file_type: str) -> str:
        """Phương thức điều phối trích xuất text dựa trên loại file."""
        if not file_content or len(file_content) == 0:
            raise ValidationException("Nội dung file rỗng. Không thể xử lý.")

        ft = file_type.lower().strip().replace(".", "")
        if ft == "pdf":
            raw_text = self.load_pdf(file_content)
        elif ft in ("docx", "doc"):
            raw_text = self.load_docx(file_content)
        elif ft in ("txt", "text"):
            raw_text = self.load_txt(file_content)
        else:
            raise ValidationException(
                message=f"Định dạng file '.{ft}' không được hỗ trợ. Chỉ hỗ trợ: pdf, docx, txt.",
                details={"file_type": ft},
            )

        if not raw_text.strip():
            raise ValidationException(
                message="Tài liệu không chứa nội dung văn bản có thể trích xuất (tài liệu rỗng hoặc chỉ có ảnh scan)."
            )

        return raw_text

