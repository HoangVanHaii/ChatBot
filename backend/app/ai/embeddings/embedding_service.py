"""Embedding Service Module using Google Gemini Embedding

Initializes GoogleGenerativeAIEmbeddings independently from the Chat Model.
Maintains dimensional consistency between document indexing and query retrieval.
"""

import logging
from typing import List, Optional
from langchain_core.embeddings import Embeddings

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableException, ValidationException

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Service chịu trách nhiệm vector hóa văn bản sử dụng Google Gemini Embedding Model."""

    def __init__(self, embedding_model: Optional[str] = None):
        self.settings = get_settings()
        self.model_name = embedding_model or self.settings.GEMINI_EMBEDDING_MODEL
        self._dimension: Optional[int] = None
        self._embeddings_client: Optional[Embeddings] = None

    def _get_client(self) -> Embeddings:
        """Khởi tạo lazy client GoogleGenerativeAIEmbeddings."""
        if self._embeddings_client is None:
            if not self.settings.GOOGLE_API_KEY or self.settings.GOOGLE_API_KEY == "YOUR_GEMINI_API_KEY":
                logger.warning("GOOGLE_API_KEY chưa được cấu hình. Các tác vụ Embedding thực tế sẽ yêu cầu API Key hợp lệ.")

            try:
                from langchain_google_genai import GoogleGenerativeAIEmbeddings

                # Đảm bảo model_name có tiền tố 'models/' theo chuẩn Google API v1beta
                formatted_model = self.model_name
                if not formatted_model.startswith("models/"):
                    formatted_model = f"models/{formatted_model}"

                self._embeddings_client = GoogleGenerativeAIEmbeddings(
                    model=formatted_model,
                    google_api_key=self.settings.GOOGLE_API_KEY,
                )
            except Exception as exc:
                logger.error(f"Khởi tạo GoogleGenerativeAIEmbeddings thất bại: {exc}")
                raise ServiceUnavailableException(
                    message="Không thể khởi tạo dịch vụ Google Gemini Embedding",
                    details={"model": self.model_name, "error": str(exc)},
                )
        return self._embeddings_client

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Vector hóa danh sách các đoạn văn bản (chunks)."""
        if not texts:
            return []

        # Lọc bỏ văn bản rỗng
        clean_texts = [t.strip() for t in texts if t and t.strip()]
        if not clean_texts:
            raise ValidationException("Danh sách văn bản cần embedding không có nội dung hợp lệ.")

        try:
            client = self._get_client()
            vectors = client.embed_documents(clean_texts)
            if vectors and len(vectors) > 0 and self._dimension is None:
                self._dimension = len(vectors[0])
            return vectors
        except Exception as exc:
            logger.error(f"Lỗi khi gọi Gemini Embedding API (embed_documents): {exc}")
            raise ServiceUnavailableException(
                message="Lỗi khi tạo vector embedding từ Google Gemini API",
                details={"error": str(exc)},
            )

    def embed_query(self, text: str) -> List[float]:
        """Vector hóa câu hỏi của người dùng để truy vấn tương đồng."""
        if not text or not text.strip():
            raise ValidationException("Câu hỏi cần truy vấn không được để trống.")

        try:
            client = self._get_client()
            vector = client.embed_query(text.strip())
            if vector and self._dimension is None:
                self._dimension = len(vector)
            return vector
        except Exception as exc:
            logger.error(f"Lỗi khi gọi Gemini Embedding API (embed_query): {exc}")
            raise ServiceUnavailableException(
                message="Lỗi khi tạo vector truy vấn từ Google Gemini API",
                details={"error": str(exc)},
            )

    def get_embedding_dimension(self) -> int:
        """Lấy chiều dữ liệu của vector embedding (ví dụ 768 chiều với gemini-embedding-001)."""
        if self._dimension is not None:
            return self._dimension

        # Thử nghiệm với chuỗi kiểm tra ngắn nếu chưa xác định được dimension
        test_vector = self.embed_query("kiểm tra kích thước embedding")
        self._dimension = len(test_vector)
        return self._dimension

