"""Analytics API Endpoint (Admin Only)"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_admin
from app.models.user import User
from app.schemas.analytics import AnalyticsResponse
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "",
    response_model=AnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Báo cáo phân tích KPI và hiệu năng hệ thống (Admin)",
)
async def get_analytics(
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> AnalyticsResponse:
    """Trả về các chỉ số KPI: Tỷ lệ Fallback, tin nhắn theo ngày, phân bố hội thoại, ticket hoàn tất."""
    analytics_service = AnalyticsService(session)
    return await analytics_service.get_analytics()

