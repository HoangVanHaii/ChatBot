"""FAISS Vector Store Manager Module

Manages local FAISS index persistence, vector ID mapping, similarity search with calibrated scores,
document insertion, deletion, and index rebuilding.
"""

import logging
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional, Tuple
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document as LCDocument

from app.ai.embeddings.embedding_service import EmbeddingService
from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableException, ValidationException

logger = logging.getLogger(__name__)


class FAISSVectorStore:
    """Quản lý lưu trữ và truy vấn chỉ mục vector FAISS cục bộ (thread-safe & lazy-load)."""

    def __init__(self, embedding_service: Optional[EmbeddingService] = None, lazy: bool = False):
        self.settings = get_settings()
        self.embedding_service = embedding_service or EmbeddingService()
        self.index_path = Path(self.settings.FAISS_INDEX_PATH)
        self.vector_store: Optional[FAISS] = None
        self._lock = threading.RLock()
        self._loaded_mtime: Optional[float] = None

        # Đảm bảo thư mục lưu trữ index tồn tại
        self.index_path.mkdir(parents=True, exist_ok=True)
        if not lazy:
            self.load_or_create()

    def _index_files_exist(self) -> bool:
        """Kiểm tra sự tồn tại của file chỉ mục FAISS trên đĩa."""
        faiss_file = self.index_path / "index.faiss"
        pkl_file = self.index_path / "index.pkl"
        return faiss_file.exists() and pkl_file.exists()

    def _get_disk_mtime(self) -> Optional[float]:
        """Lấy thời gian chỉnh sửa mới nhất của file index.faiss trên đĩa."""
        faiss_file = self.index_path / "index.faiss"
        try:
            return faiss_file.stat().st_mtime if faiss_file.exists() else None
        except OSError:
            return None

    def ensure_loaded(self) -> None:
        """Đảm bảo FAISS index đã nạp và tự động nạp lại nếu file trên đĩa mới hơn."""
        with self._lock:
            disk_mtime = self._get_disk_mtime()
            if self.vector_store is None or (
                disk_mtime is not None
                and self._loaded_mtime is not None
                and disk_mtime > self._loaded_mtime
            ):
                self.load_or_create()

    def load_or_create(self) -> None:
        """Nạp chỉ mục FAISS từ ổ đĩa nếu tồn tại, ngược lại khởi tạo mới."""
        with self._lock:
            if self._index_files_exist():
                try:
                    logger.info(f"Đang nạp FAISS index từ: {self.index_path.resolve()}")
                    self.vector_store = FAISS.load_local(
                        folder_path=str(self.index_path),
                        embeddings=self.embedding_service._get_client(),
                        allow_dangerous_deserialization=True,  # An toàn vì chỉ nạp từ thư mục nội bộ của hệ thống
                    )
                    self._loaded_mtime = self._get_disk_mtime()
                    logger.info("Nạp FAISS index thành công.")
                    return
                except Exception as exc:
                    logger.warning(
                        f"Không thể nạp FAISS index cũ ({exc}). Hệ thống sẽ tạo chỉ mục mới."
                    )

            # Khởi tạo index mới với một document mồi (sau đó xóa hoặc làm rỗng)
            try:
                init_doc = LCDocument(
                    page_content="System Knowledge Base Initializer",
                    metadata={"source": "init", "is_init": True},
                )
                self.vector_store = FAISS.from_documents(
                    documents=[init_doc],
                    embedding=self.embedding_service._get_client(),
                )
                self.save_local()
                logger.info("Đã tạo mới FAISS index.")
            except Exception as exc:
                logger.error(f"Khởi tạo FAISS Vector Store thất bại: {exc}")
                raise ServiceUnavailableException(
                    message="Không thể khởi tạo cơ sở dữ liệu vector FAISS",
                    details={"error": str(exc)},
                )

    def save_local(self) -> None:
        """Lưu trữ chỉ mục FAISS xuống ổ đĩa cục bộ để persist qua các lần restart."""
        with self._lock:
            if self.vector_store is not None:
                try:
                    self.vector_store.save_local(str(self.index_path))
                    self._loaded_mtime = self._get_disk_mtime()
                    logger.debug(f"Đã lưu FAISS index vào {self.index_path}")
                except Exception as exc:
                    logger.error(f"Lỗi khi lưu FAISS index xuống đĩa: {exc}")
                    raise ServiceUnavailableException(
                        message="Lỗi ghi dữ liệu FAISS index xuống đĩa",
                        details={"error": str(exc)},
                    )

    def add_documents(self, documents: List[LCDocument], ids: Optional[List[str]] = None) -> List[str]:
        """Thêm các đoạn văn bản (chunks) kèm ID tương ứng vào FAISS index."""
        if not documents:
            return []

        with self._lock:
            self.ensure_loaded()
            try:
                added_ids = self.vector_store.add_documents(documents=documents, ids=ids)
                self.save_local()
                logger.info(f"Đã thêm và lưu trữ {len(documents)} vectors vào FAISS.")
                return added_ids
            except Exception as exc:
                logger.error(f"Lỗi khi thêm documents vào FAISS: {exc}")
                raise ServiceUnavailableException(
                    message="Lỗi khi lập chỉ mục vector vào FAISS",
                    details={"error": str(exc)},
                )

    @staticmethod
    def _calculate_similarity_score(distance: float) -> float:
        """Quy đổi khoảng cách L2 distance của FAISS về điểm tương đồng chuẩn [0.0, 1.0].

        Với vector chuẩn hóa L2, khoảng cách d nằm trong [0, 2].
        Khoảng cách d = 0 tương ứng với score 1.0 (trùng khớp tuyệt đối).
        """
        # Công thức chuẩn hóa: score = max(0.0, 1.0 - (distance / 2.0))
        # Hoặc dùng dạng sigmoid / inverse: 1.0 / (1.0 + distance)
        # Sử dụng 1.0 / (1.0 + max(0.0, distance)) để luôn mượt mà trong dải [0, 1]
        score = 1.0 / (1.0 + max(0.0, float(distance)))
        return round(score, 4)

    def similarity_search_with_score(
        self,
        query: str,
        k: Optional[int] = None,
        threshold: Optional[float] = None,
    ) -> List[Tuple[LCDocument, float]]:
        """Tìm kiếm Top-K vector tương đồng nhất với câu hỏi.

        Trả về danh sách (LCDocument, similarity_score) đã lọc theo threshold.
        """
        if not query or not query.strip():
            return []

        with self._lock:
            self.ensure_loaded()
            top_k = k or self.settings.TOP_K
            min_threshold = threshold if threshold is not None else self.settings.SIMILARITY_THRESHOLD

            try:
                # LangChain FAISS trả về (doc, l2_distance)
                results_with_distance = self.vector_store.similarity_search_with_score(
                    query=query.strip(),
                    k=top_k * 2,  # Lấy dôi ra để lọc theo ngưỡng
                )

                scored_docs: List[Tuple[LCDocument, float]] = []
                for doc, distance in results_with_distance:
                    # Bỏ qua document khởi tạo
                    if doc.metadata.get("is_init"):
                        continue

                    sim_score = self._calculate_similarity_score(distance)
                    if sim_score >= min_threshold:
                        scored_docs.append((doc, sim_score))

                # Sắp xếp theo score giảm dần và lấy đúng top_k
                scored_docs.sort(key=lambda x: x[1], reverse=True)
                final_results = scored_docs[:top_k]

                logger.info(
                    f"FAISS Retrieval: Tìm thấy {len(final_results)} chunks phù hợp "
                    f"(query='{query[:30]}...', threshold={min_threshold})"
                )
                return final_results
            except Exception as exc:
                logger.error(f"Lỗi khi tìm kiếm trong FAISS: {exc}")
                raise ServiceUnavailableException(
                    message="Lỗi truy vấn cơ sở dữ liệu vector FAISS",
                    details={"error": str(exc)},
                )

    def delete_documents(self, ids: List[str]) -> bool:
        """Xóa các vector theo danh sách IDs khỏi FAISS index."""
        if not ids:
            return False

        with self._lock:
            self.ensure_loaded()
            if self.vector_store is None:
                return False
            try:
                self.vector_store.delete(ids)
                self.save_local()
                logger.info(f"Đã xóa {len(ids)} vectors khỏi FAISS.")
                return True
            except Exception as exc:
                logger.warning(f"Lỗi khi xóa vector khỏi FAISS: {exc}")
                return False


_shared_store_lock = threading.RLock()
_shared_faiss_store: Optional[FAISSVectorStore] = None


def get_shared_faiss_store() -> FAISSVectorStore:
    """Trả về singleton FAISSVectorStore dùng chung trong process (lazy-load, thread-safe)."""
    global _shared_faiss_store
    if _shared_faiss_store is None:
        with _shared_store_lock:
            if _shared_faiss_store is None:
                _shared_faiss_store = FAISSVectorStore(lazy=True)
    return _shared_faiss_store

