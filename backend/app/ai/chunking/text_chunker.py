"""Text Chunking Module using LangChain RecursiveCharacterTextSplitter

Splits long documents into semantically coherent chunks while preserving sentence boundaries.
"""

from dataclasses import dataclass
import logging
from typing import Any, Dict, List, Optional
import uuid

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:
    from langchain.text_splitter import RecursiveCharacterTextSplitter

from app.core.config import get_settings
from app.core.exceptions import ValidationException

logger = logging.getLogger(__name__)


@dataclass
class ProcessedChunk:
    """Cấu trúc dữ liệu chứa thông tin của một chunk sau khi phân đoạn."""
    chunk_index: int
    content: str
    token_count: int
    metadata: Dict[str, Any]


class TextChunker:
    """OOP Component chia nhỏ tài liệu văn bản thành các chunk kích thước tối ưu cho RAG."""

    def __init__(
        self,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
    ):
        settings = get_settings()
        self.chunk_size = chunk_size or settings.CHUNK_SIZE
        self.chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP

        if self.chunk_overlap >= self.chunk_size:
            raise ValidationException("chunk_overlap phải nhỏ hơn chunk_size.")

        # Khởi tạo RecursiveCharacterTextSplitter với danh sách phân tách ưu tiên
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            length_function=len,
            separators=[
                "\n\n",   # Ưu tiên ngắt đoạn văn bản
                "\n",     # Ngắt dòng
                ". ",     # Ngắt câu chấm
                "? ",     # Câu hỏi
                "! ",     # Câu cảm
                "; ",     # Dấu chấm phẩy
                ", ",     # Dấu phẩy
                " ",      # Dấu cách
                "",       # Ngắt từng ký tự nếu quá dài
            ],
            keep_separator=True,
        )

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Ước tính số lượng token của đoạn văn bản (trung bình ~4 ký tự hoặc 0.75 từ/token)."""
        if not text:
            return 0
        words = len(text.split())
        chars = len(text)
        # Đối với tiếng Việt/tiếng Anh, ước tính trung bình words * 1.3 hoặc chars / 4
        return max(1, int(max(words * 1.3, chars / 4.0)))

    def split_text(
        self,
        text: str,
        document_id: Optional[uuid.UUID] = None,
        source_name: Optional[str] = None,
    ) -> List[ProcessedChunk]:
        """Chia văn bản thành danh sách các ProcessedChunk có index và metadata."""
        if not text or not text.strip():
            raise ValidationException("Văn bản cần chia đoạn không được rỗng.")

        raw_splits = self.splitter.split_text(text)
        processed_chunks: List[ProcessedChunk] = []

        seen_contents = set()

        for idx, split_content in enumerate(raw_splits):
            clean_chunk = split_content.strip()
            if not clean_chunk:
                continue

            # Deduplication: Bỏ qua các chunk trùng lặp liên tiếp không cần thiết
            chunk_hash = hash(clean_chunk)
            if chunk_hash in seen_contents:
                continue
            seen_contents.add(chunk_hash)

            token_count = self.estimate_tokens(clean_chunk)
            meta = {
                "chunk_index": len(processed_chunks),
                "document_id": str(document_id) if document_id else None,
                "source": source_name or "unknown",
                "char_length": len(clean_chunk),
            }

            processed_chunks.append(
                ProcessedChunk(
                    chunk_index=len(processed_chunks),
                    content=clean_chunk,
                    token_count=token_count,
                    metadata=meta,
                )
            )

        logger.info(
            f"Đã chia văn bản ({len(text)} ký tự) thành {len(processed_chunks)} chunks "
            f"(chunk_size={self.chunk_size}, overlap={self.chunk_overlap})"
        )
        return processed_chunks

