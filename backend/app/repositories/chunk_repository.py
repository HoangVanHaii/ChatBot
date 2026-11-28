"""Document Chunk Repository Implementation"""

from typing import List
import uuid
from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import DocumentChunk
from app.repositories.base import BaseRepository


class ChunkRepository(BaseRepository[DocumentChunk]):
    """Repository quản lý truy xuất bảng document_chunks."""

    def __init__(self, session: AsyncSession):
        super().__init__(DocumentChunk, session)

    async def create_batch(self, chunks: List[DocumentChunk]) -> List[DocumentChunk]:
        """Lưu hàng loạt (batch insert) các chunk vào database."""
        if not chunks:
            return []
        self.session.add_all(chunks)
        await self.session.flush()
        return chunks

    async def get_by_document(self, document_id: uuid.UUID) -> List[DocumentChunk]:
        """Lấy tất cả chunk của một tài liệu theo thứ tự chunk_index."""
        stmt = (
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def delete_by_document(self, document_id: uuid.UUID) -> int:
        """Xóa tất cả chunk thuộc về một document_id."""
        stmt = delete(DocumentChunk).where(DocumentChunk.document_id == document_id)
        result = await self.session.execute(stmt)
        return result.rowcount

    async def count_by_document(self, document_id: uuid.UUID) -> int:
        """Đếm số lượng chunk của một tài liệu."""
        stmt = (
            select(func.count(DocumentChunk.id))
            .where(DocumentChunk.document_id == document_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0

