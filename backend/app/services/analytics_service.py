"""Analytics Service Module using Pandas for Data Aggregation

Calculates key performance metrics, fallback rates, conversation statuses, and daily volumes.
"""

from datetime import datetime
import logging
from typing import Dict, List
import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat_history import ChatHistory
from app.models.conversation import Conversation
from app.models.enums import ConversationStatus, SenderType, TicketStatus
from app.models.support_ticket import SupportTicket
from app.schemas.analytics import AnalyticsResponse, DailyMessageStat, StatusStat

logger = logging.getLogger(__name__)


class AnalyticsService:
    """Service phân tích thống kê hiệu năng vận hành hệ thống sử dụng Pandas."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_analytics(self) -> AnalyticsResponse:
        """Thu thập dữ liệu thô từ cơ sở dữ liệu và tổng hợp bằng Pandas DataFrames."""
        # 1. Truy vấn toàn bộ tin nhắn
        msg_stmt = select(ChatHistory.id, ChatHistory.sender_type, ChatHistory.is_fallback, ChatHistory.created_at)
        msg_res = await self.session.execute(msg_stmt)
        msg_rows = msg_res.all()

        # 2. Truy vấn toàn bộ hội thoại
        conv_stmt = select(Conversation.id, Conversation.status, Conversation.created_at)
        conv_res = await self.session.execute(conv_stmt)
        conv_rows = conv_res.all()

        # 3. Truy vấn tickets
        ticket_stmt = select(SupportTicket.id, SupportTicket.status)
        ticket_res = await self.session.execute(ticket_stmt)
        ticket_rows = ticket_res.all()

        # Khởi tạo DataFrames với Pandas
        df_msgs = pd.DataFrame(msg_rows, columns=["id", "sender_type", "is_fallback", "created_at"]) if msg_rows else pd.DataFrame(columns=["id", "sender_type", "is_fallback", "created_at"])
        df_convs = pd.DataFrame(conv_rows, columns=["id", "status", "created_at"]) if conv_rows else pd.DataFrame(columns=["id", "status", "created_at"])
        df_tickets = pd.DataFrame(ticket_rows, columns=["id", "status"]) if ticket_rows else pd.DataFrame(columns=["id", "status"])

        # Chuẩn hóa giá trị Enum sang string để Pandas lọc chính xác
        if not df_msgs.empty:
            df_msgs["sender_type"] = df_msgs["sender_type"].apply(lambda x: x.value if hasattr(x, "value") else str(x))
        if not df_convs.empty:
            df_convs["status"] = df_convs["status"].apply(lambda x: x.value if hasattr(x, "value") else str(x))
        if not df_tickets.empty:
            df_tickets["status"] = df_tickets["status"].apply(lambda x: x.value if hasattr(x, "value") else str(x))

        # Tính toán các chỉ số cơ bản
        total_messages = len(df_msgs)
        total_conversations = len(df_convs)

        # Thống kê AI Responses và Fallback
        df_ai = df_msgs[df_msgs["sender_type"] == "AI"] if not df_msgs.empty else pd.DataFrame()
        total_ai_responses = len(df_ai)
        
        fallback_count = 0
        successful_ai_responses = 0
        fallback_rate = 0.0
        ai_success_rate = 100.0

        if total_ai_responses > 0:
            fallback_count = int(df_ai["is_fallback"].sum())
            successful_ai_responses = total_ai_responses - fallback_count
            fallback_rate = round((fallback_count / total_ai_responses) * 100, 2)
            ai_success_rate = round(100.0 - fallback_rate, 2)

        # Thống kê Ticket đã giải quyết
        resolved_tickets_count = 0
        if not df_tickets.empty:
            resolved_tickets_count = int((df_tickets["status"] == "RESOLVED").sum())

        # Thống kê tin nhắn theo ngày (Daily message stats)
        messages_by_date: List[DailyMessageStat] = []
        if not df_msgs.empty and "created_at" in df_msgs:
            df_msgs["date"] = pd.to_datetime(df_msgs["created_at"]).dt.strftime("%Y-%m-%d")
            daily_counts = df_msgs.groupby("date").size().reset_index(name="count")
            for _, row in daily_counts.iterrows():
                messages_by_date.append(
                    DailyMessageStat(date=str(row["date"]), message_count=int(row["count"]))
                )

        # Thống kê hội thoại theo trạng thái (Status stats)
        conversations_by_status: List[StatusStat] = []
        if not df_convs.empty and "status" in df_convs:
            status_counts = df_convs.groupby("status").size().reset_index(name="count")
            for _, row in status_counts.iterrows():
                val = row["status"].value if hasattr(row["status"], "value") else str(row["status"])
                conversations_by_status.append(StatusStat(status=val, count=int(row["count"])))

        return AnalyticsResponse(
            total_messages=total_messages,
            total_conversations=total_conversations,
            total_ai_responses=total_ai_responses,
            successful_ai_responses=successful_ai_responses,
            fallback_count=fallback_count,
            fallback_rate=fallback_rate,
            ai_success_rate=ai_success_rate,
            resolved_tickets_count=resolved_tickets_count,
            messages_by_date=messages_by_date,
            conversations_by_status=conversations_by_status,
        )

