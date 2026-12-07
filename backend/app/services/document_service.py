"""Document Management and Ingestion Pipeline Service

Coordinates file upload, MinIO storage, text extraction, chunking, deduplication,
FAISS vector indexing, and background asynchronous document processing.
"""

import logging
from typing import BinaryIO, List, Optional, Tuple, Union
import uuid
from langchain_core.documents import Document as LCDocument
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.chunking.text_chunker import TextChunker
from app.ai.loaders.data_loader import DataLoader
from app.ai.loaders.web_scraper import WebScraper
from app.ai.vectorstore.faiss_store import get_shared_faiss_store
from app.core.config import get_settings
from app.core.exceptions import (
    ConflictException,
    NotFoundException,
    ValidationException,
)
from app.db.database import AsyncSessionLocal
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.models.enums import DocumentProcessingStatus, DocumentSourceType
from app.repositories.chunk_repository import ChunkRepository
from app.repositories.document_repository import DocumentRepository
from app.schemas.document import DocumentResponse, DocumentStatusResponse
from app.storage.minio_storage import MinIOStorageService

logger = logging.getLogger(__name__)


class DocumentService:
    """Service điều phối toàn bộ vòng đời tài liệu Knowledge Base."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.doc_repo = DocumentRepository(session)
        self.chunk_repo = ChunkRepository(session)
        self.storage = MinIOStorageService()
        self.loader = DataLoader()
        self.chunker = TextChunker()
        self.settings = get_settings()

    async def upload_document(
        self,
        file_content: bytes,
        original_filename: str,
        uploaded_by: Optional[uuid.UUID] = None,
        category: Optional[str] = None,
    ) -> Document:
        """Tiếp nhận file upload, kiểm tra định dạng/dung lượng, tải lên MinIO và lưu metadata DB."""
        # 1. Kiểm tra định dạng đuôi file
        ext = original_filename.split(".")[-1].lower() if "." in original_filename else ""
        if ext not in self.settings.allowed_extensions_list:
            raise ValidationException(
                f"Định dạng '.{ext}' không được hỗ trợ. Các định dạng hợp lệ: {self.settings.ALLOWED_EXTENSIONS}"
            )

        # 2. Kiểm tra dung lượng
        if len(file_content) > self.settings.max_upload_size_bytes:
            raise ValidationException(
                f"Dung lượng file vượt quá giới hạn cho phép {self.settings.MAX_UPLOAD_SIZE_MB}MB"
            )

        # 3. Kiểm tra trùng lặp bằng SHA-256
        file_hash = DataLoader.compute_sha256(file_content)
        existing = await self.doc_repo.get_by_hash(file_hash)
        if existing:
            raise ConflictException(
                f"Tài liệu đã tồn tại trong Knowledge Base với tên '{existing.original_filename}' (ID: {existing.id})"
            )

        # 4. Tạo document_id và object_key MinIO an toàn
        doc_id = uuid.uuid4()
        object_key = self.storage.build_object_key(doc_id, original_filename)

        # 5. Lưu file vào MinIO
        self.storage.upload_file(
            file_data=file_content,
            object_key=object_key,
            content_type=f"application/{ext}",
        )

        # 6. Lưu metadata vào PostgreSQL với trạng thái PENDING
        new_doc = Document(
            id=doc_id,
            filename=MinIOStorageService.sanitize_filename(original_filename),
            original_filename=original_filename,
            object_key=object_key,
            bucket_name=self.settings.MINIO_BUCKET_NAME,
            file_type=ext,
            file_size=len(file_content),
            file_hash=file_hash,
            source_type=DocumentSourceType.UPLOAD,
            category=category or "Chung",
            processing_status=DocumentProcessingStatus.PENDING,
            uploaded_by=uploaded_by,
        )

        created_doc = await self.doc_repo.create(new_doc)
        return created_doc

    async def scrape_and_ingest_url(
        self,
        url: str,
        category: Optional[str] = "FAQ Web",
        uploaded_by: Optional[uuid.UUID] = None,
    ) -> Document:
        """Thu thập nội dung từ website FAQ, lưu bản snapshot vào MinIO và tạo bản ghi DB."""
        scraper = WebScraper()
        scraped_data = await scraper.scrape_website(url)

        content_bytes = scraped_data["content"].encode("utf-8")
        file_hash = DataLoader.compute_sha256(content_bytes)

        existing = await self.doc_repo.get_by_hash(file_hash)
        if existing:
            raise ConflictException(
                f"Nội dung từ URL này đã được thu thập trước đó (Document ID: {existing.id})"
            )

        doc_id = uuid.uuid4()
        filename = f"web_{doc_id.hex[:8]}.txt"
        object_key = f"documents/{str(doc_id)}/{filename}"

        # Lưu bản sao lưu text vào MinIO
        self.storage.upload_file(
            file_data=content_bytes,
            object_key=object_key,
            content_type="text/plain; charset=utf-8",
        )

        new_doc = Document(
            id=doc_id,
            filename=filename,
            original_filename=scraped_data["title"][:250],
            object_key=object_key,
            bucket_name=self.settings.MINIO_BUCKET_NAME,
            file_type="txt",
            file_size=len(content_bytes),
            file_hash=file_hash,
            source_type=DocumentSourceType.WEB,
            source_url=url,
            category=category,
            content_summary=scraped_data["content_summary"],
            processing_status=DocumentProcessingStatus.PENDING,
            uploaded_by=uploaded_by,
        )

        return await self.doc_repo.create(new_doc)

    async def process_document_pipeline(self, document_id: uuid.UUID) -> None:
        """Quy trình xử lý tài liệu chạy nền (Background Task).

        Tải file từ MinIO -> Trích xuất text -> Làm sạch -> Chunking -> Lưu DB Chunks -> Lập chỉ mục FAISS -> Hoàn tất.
        """
        async with AsyncSessionLocal() as session:
            doc_repo = DocumentRepository(session)
            chunk_repo = ChunkRepository(session)
            storage = MinIOStorageService()
            loader = DataLoader()
            chunker = TextChunker()

            doc = await doc_repo.get_by_id(document_id)
            if not doc:
                logger.error(f"Pipeline không tìm thấy Document ID: {document_id}")
                return

            try:
                # 1. Chuyển trạng thái sang PROCESSING
                await doc_repo.update_status(document_id, DocumentProcessingStatus.PROCESSING)
                await session.commit()
                logger.info(f"Bắt đầu xử lý tài liệu {doc.original_filename} (ID: {document_id})")

                # 2. Tải nội dung file từ MinIO
                file_bytes = storage.download_file(doc.object_key)

                # 3. Trích xuất văn bản theo định dạng
                raw_text = loader.extract_text(file_bytes, doc.file_type)

                # 4. Phân đoạn văn bản thành các Chunks
                processed_chunks = chunker.split_text(
                    text=raw_text,
                    document_id=doc.id,
                    source_name=doc.original_filename,
                )

                if not processed_chunks:
                    raise ValidationException("Không thể tạo chunks từ nội dung tài liệu.")

                # 5. Lưu các Chunks vào PostgreSQL
                db_chunks = []
                lc_documents = []
                vector_ids = []

                for chunk in processed_chunks:
                    vector_id = f"{doc.id}_{chunk.chunk_index}"
                    db_chunk = DocumentChunk(
                        id=uuid.uuid4(),
                        document_id=doc.id,
                        chunk_index=chunk.chunk_index,
                        content=chunk.content,
                        faiss_vector_id=vector_id,
                        token_count=chunk.token_count,
                    )
                    db_chunks.append(db_chunk)

                    # Chuẩn bị cho FAISS vector store
                    lc_doc = LCDocument(
                        page_content=chunk.content,
                        metadata={
                            "document_id": str(doc.id),
                            "chunk_index": chunk.chunk_index,
                            "source": doc.original_filename,
                            "category": doc.category or "",
                        },
                    )
                    lc_documents.append(lc_doc)
                    vector_ids.append(vector_id)

                # Xóa các chunk cũ nếu re-ingest
                await chunk_repo.delete_by_document(doc.id)
                await chunk_repo.create_batch(db_chunks)

                # 6. Lập chỉ mục Vector trong FAISS (dùng shared store để đồng bộ ngay trên RAM)
                try:
                    vector_store = get_shared_faiss_store()
                    vector_store.add_documents(documents=lc_documents, ids=vector_ids)
                except Exception as faiss_err:
                    logger.warning(
                        f"Không thể lập chỉ mục FAISS ngay (có thể do API key Gemini chưa có): {faiss_err}"
                    )

                # 7. Cập nhật summary nếu chưa có
                if not doc.content_summary and len(raw_text) > 0:
                    doc.content_summary = raw_text[:300].strip() + "..."

                # 8. Cập nhật trạng thái thành COMPLETED
                doc.processing_status = DocumentProcessingStatus.COMPLETED
                doc.error_message = None
                await session.commit()
                logger.info(
                    f"Xử lý tài liệu hoàn tất: {doc.original_filename} ({len(db_chunks)} chunks)"
                )

            except Exception as exc:
                await session.rollback()
                logger.error(f"Xử lý tài liệu thất bại ({document_id}): {exc}", exc_info=True)
                await doc_repo.update_status(
                    document_id,
                    DocumentProcessingStatus.FAILED,
                    error_message=str(exc)[:500],
                )
                await session.commit()

    async def delete_document(self, document_id: uuid.UUID) -> bool:
        """Xóa tài liệu đồng bộ: Đánh dấu DELETING -> Xóa FAISS -> Xóa Chunks DB -> Xóa MinIO -> Xóa DB."""
        doc = await self.doc_repo.get_by_id(document_id)
        if not doc:
            raise NotFoundException(f"Không tìm thấy tài liệu ID: {document_id}")

        # 1. Đánh dấu DELETING
        await self.doc_repo.update_status(document_id, DocumentProcessingStatus.DELETING)

        # 2. Xóa vectors trong FAISS
        chunks = await self.chunk_repo.get_by_document(document_id)
        if chunks:
            vector_ids = [c.faiss_vector_id for c in chunks if c.faiss_vector_id]
            try:
                vector_store = get_shared_faiss_store()
                vector_store.delete_documents(vector_ids)
            except Exception as e:
                logger.warning(f"Lỗi khi xóa vector FAISS của document {document_id}: {e}")

        # 3. Xóa các chunk trong database
        await self.chunk_repo.delete_by_document(document_id)

        # 4. Xóa file gốc trên MinIO
        self.storage.delete_file(doc.object_key)

        # 5. Xóa bản ghi document trong database
        await self.doc_repo.delete_by_id(document_id)
        return True

    async def get_document_status(self, document_id: uuid.UUID) -> DocumentStatusResponse:
        """Tra cứu trạng thái xử lý và số lượng chunks của tài liệu."""
        doc = await self.doc_repo.get_by_id(document_id)
        if not doc:
            raise NotFoundException(f"Không tìm thấy tài liệu ID: {document_id}")

        chunks_count = await self.chunk_repo.count_by_document(document_id)
        return DocumentStatusResponse(
            document_id=doc.id,
            processing_status=doc.processing_status,
            error_message=doc.error_message,
            chunks_count=chunks_count,
            updated_at=doc.updated_at,
        )
