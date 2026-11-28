"""Document Repository Implementation"""

from typing import List, Optional
import uuid
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.enums import DocumentProcessingStatus
from app.repositories.base import BaseRepository


class DocumentRepository(BaseRepository[Document]):
    """Repository quản lý truy xuất bảng documents."""

    def __init__(self, session: AsyncSession):
        super().__init__(Document, session)

    async def get_by_hash(self, file_hash: str) -> Optional[Document]:
        """Tìm tài liệu theo mã băm SHA-256 để chống trùng lặp."""
        stmt = (
            select(Document)
            .where(Document.file_hash == file_hash)
            .where(Document.processing_status != DocumentProcessingStatus.DELETING)
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_with_chunks(self, document_id: uuid.UUID) -> Optional[Document]:
        """Lấy chi tiết tài liệu kèm danh sách các chunks."""
        stmt = (
            select(Document)
            .options(selectinload(Document.chunks))
            .where(Document.id == document_id)
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def list_documents(
        self,
        skip: int = 0,
        limit: int = 100,
        category: Optional[str] = None,
        status: Optional[DocumentProcessingStatus] = None,
        search: Optional[str] = None,
    ) -> List[Document]:
        """Lấy danh sách tài liệu với bộ lọc category, status và tìm kiếm."""
        stmt = (
            select(Document)
            .options(selectinload(Document.chunks))
            .where(Document.processing_status != DocumentProcessingStatus.DELETING)
        )

        if category:
            stmt = stmt.where(Document.category.ilike(f"%{category.strip()}%"))
        if status:
            stmt = stmt.where(Document.processing_status == status)
        if search:
            search_pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Document.filename.ilike(search_pattern),
                    Document.original_filename.ilike(search_pattern),
                    Document.category.ilike(search_pattern),
                )
            )

        stmt = stmt.order_by(Document.upload_date.desc()).offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_status(
        self,
        document_id: uuid.UUID,
        status: DocumentProcessingStatus,
        error_message: Optional[str] = None,
    ) -> Optional[Document]:
        """Cập nhật trạng thái xử lý và ghi nhận lỗi nếu có."""
        doc = await self.get_by_id(document_id)
        if not doc:
            return None
        doc.processing_status = status
        doc.error_message = error_message
        await self.session.flush()
        await self.session.refresh(doc)
        return doc

