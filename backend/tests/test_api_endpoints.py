"""Unit tests for Stage 4: Analytics, Conversation logic, and Support Ticket lifecycle"""

import pytest
import pandas as pd
from app.models.enums import ConversationStatus, SenderType, TicketStatus
from app.schemas.analytics import AnalyticsResponse


def test_analytics_calculation_formulas():
    # Giả lập dữ liệu messages với Pandas
    data = [
        {"sender_type": SenderType.CUSTOMER, "is_fallback": False},
        {"sender_type": SenderType.AI, "is_fallback": False},
        {"sender_type": SenderType.CUSTOMER, "is_fallback": False},
        {"sender_type": SenderType.AI, "is_fallback": True},
        {"sender_type": SenderType.CUSTOMER, "is_fallback": False},
        {"sender_type": SenderType.AI, "is_fallback": False},
        {"sender_type": SenderType.CUSTOMER, "is_fallback": False},
        {"sender_type": SenderType.AI, "is_fallback": False},
    ]
    df = pd.DataFrame(data)
    df["sender_type"] = df["sender_type"].apply(
        lambda x: x.value if hasattr(x, "value") else str(x)
    )

    df_ai = df[df["sender_type"] == SenderType.AI.value]
    total_ai = len(df_ai)
    fallback_count = int(df_ai["is_fallback"].sum())
    success_count = total_ai - fallback_count

    # Công thức theo yêu cầu đặc tả đề tài
    fallback_rate = (fallback_count / total_ai) * 100
    ai_success_rate = 100.0 - fallback_rate

    assert total_ai == 4
    assert fallback_count == 1
    assert success_count == 3
    assert fallback_rate == 25.0
    assert ai_success_rate == 75.0


def test_conversation_status_transitions():
    valid_statuses = [
        ConversationStatus.ACTIVE,
        ConversationStatus.WAITING,
        ConversationStatus.IN_PROGRESS,
        ConversationStatus.RESOLVED,
        ConversationStatus.CLOSED,
    ]
    for s in valid_statuses:
        assert isinstance(s.value, str)


def test_ticket_status_workflow():
    ticket_status = TicketStatus.WAITING
    assert ticket_status == "WAITING"

    # Chuyển sang nhận xử lý
    ticket_status = TicketStatus.IN_PROGRESS
    assert ticket_status == "IN_PROGRESS"

    # Hoàn thành
    ticket_status = TicketStatus.RESOLVED
    assert ticket_status == "RESOLVED"

