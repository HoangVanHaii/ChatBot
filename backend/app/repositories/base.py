"""Base Repository Pattern Interface and Implementation

Provides generic CRUD abstractions using async SQLAlchemy 2.0.
"""

from typing import Any, Dict, Generic, List, Optional, Type, TypeVar, Union
import uuid
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Generic async repository for SQLAlchemy models."""

    def __init__(self, model: Type[ModelType], session: AsyncSession):
        self.model = model
        self.session = session

    async def get_by_id(self, id: Union[uuid.UUID, int, str]) -> Optional[ModelType]:
        """Lấy một bản ghi theo primary key id."""
        result = await self.session.execute(
            select(self.model).where(self.model.id == id)
        )
        return result.scalars().first()

    async def get_all(self, skip: int = 0, limit: int = 100) -> List[ModelType]:
        """Lấy danh sách các bản ghi kèm phân trang."""
        result = await self.session.execute(
            select(self.model).offset(skip).limit(limit)
        )
        return list(result.scalars().all())

    async def create(self, instance: ModelType) -> ModelType:
        """Thêm mới một bản ghi và commit."""
        self.session.add(instance)
        await self.session.flush()
        await self.session.refresh(instance)
        return instance

    async def update(self, db_obj: ModelType, obj_in: Dict[str, Any]) -> ModelType:
        """Cập nhật các trường dữ liệu của bản ghi."""
        for field, value in obj_in.items():
            if hasattr(db_obj, field) and value is not None:
                setattr(db_obj, field, value)
        await self.session.flush()
        await self.session.refresh(db_obj)
        return db_obj

    async def delete_by_id(self, id: Union[uuid.UUID, int, str]) -> bool:
        """Xóa một bản ghi theo id."""
        stmt = delete(self.model).where(self.model.id == id)
        result = await self.session.execute(stmt)
        return result.rowcount > 0

