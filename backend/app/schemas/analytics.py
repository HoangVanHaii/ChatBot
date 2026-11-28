"""Analytics Pydantic Schemas"""

from typing import Dict, List
from pydantic import BaseModel, Field


class DailyMessageStat(BaseModel):
    """Thống kê số lượng tin nhắn theo ngày."""
    date: str
    message_count: int


class StatusStat(BaseModel):
    """Thống kê theo trạng thái."""
    status: str
    count: int


class AnalyticsResponse(BaseModel):
    """Báo cáo chỉ số KPI và phân tích hiệu suất hệ thống."""
    total_messages: int = Field(description="Tổng số tin nhắn")
    total_conversations: int = Field(description="Tổng số cuộc hội thoại")
    total_ai_responses: int = Field(description="Tổng số câu trả lời của AI")
    successful_ai_responses: int = Field(description="Số câu trả lời AI thành công")
    fallback_count: int = Field(description="Số lần AI fallback / chuyển tiếp nhân viên")
    fallback_rate: float = Field(description="Tỷ lệ fallback (%) = (fallback_count / total_ai_responses) * 100")
    ai_success_rate: float = Field(description="Tỷ lệ giải quyết thành công của AI (%) = 100 - fallback_rate")
    resolved_tickets_count: int = Field(description="Số ticket nhân viên đã giải quyết")
    messages_by_date: List[DailyMessageStat] = Field(description="Phân bố số tin nhắn theo ngày")
    conversations_by_status: List[StatusStat] = Field(description="Phân bố hội thoại theo trạng thái")

