"""Unit tests for Stage 3: RAG Core, FAISS Scoring, Prompt Engineering, and Fallback Decisions"""

import pytest
from unittest.mock import MagicMock, AsyncMock
from app.ai.chains.prompt_templates import RAGOutput, RAG_PROMPT_TEMPLATE
from app.ai.vectorstore.faiss_store import FAISSVectorStore
from app.ai.rag_system import RAGSystem, SourceCitation


def test_rag_output_schema():
    output = RAGOutput(
        answer="Chính sách bảo hành là 12 tháng kể từ ngày mua.",
        is_fallback=False,
        confidence_score=0.95,
        reason=None,
    )
    assert output.is_fallback is False
    assert output.confidence_score == 0.95
    assert "12 tháng" in output.answer


def test_rag_output_fallback_schema():
    fallback_output = RAGOutput(
        answer="Dạ, hiện hệ thống chưa có thông tin về sản phẩm này.",
        is_fallback=True,
        confidence_score=0.2,
        reason="Không tìm thấy thông tin trong context",
    )
    assert fallback_output.is_fallback is True
    assert fallback_output.confidence_score < 0.5


def test_rag_prompt_formatting():
    messages = RAG_PROMPT_TEMPLATE.format_messages(
        retrieved_context="Chính sách đổi trả trong vòng 7 ngày.",
        conversation_history="Khách hàng: Tôi muốn đổi hàng.\nAI: Dạ được ạ.",
        user_question="Điều kiện đổi trả như thế nào?",
    )
    assert len(messages) == 2
    system_msg = messages[0].content
    human_msg = messages[1].content

    assert "AI Customer Support Agent" in system_msg
    assert "Chính sách đổi trả trong vòng 7 ngày." in human_msg
    assert "Điều kiện đổi trả như thế nào?" in human_msg


def test_faiss_similarity_score_conversion():
    # Khoảng cách 0 -> điểm tương đồng tuyệt đối = 1.0
    score_zero = FAISSVectorStore._calculate_similarity_score(0.0)
    assert score_zero == 1.0

    # Khoảng cách tăng dần -> điểm tương đồng giảm dần
    score_mid = FAISSVectorStore._calculate_similarity_score(0.5)
    score_high = FAISSVectorStore._calculate_similarity_score(1.5)
    score_far = FAISSVectorStore._calculate_similarity_score(3.0)

    assert 0.0 < score_far < score_high < score_mid < score_zero <= 1.0


def test_history_context_builder():
    history = [
        {"sender_type": "CUSTOMER", "message": "Sản phẩm A giá bao nhiêu?"},
        {"sender_type": "AI", "message": "Dạ sản phẩm A có giá 500.000 VNĐ ạ."},
        {"sender_type": "STAFF", "message": "Chào bạn, mình là nhân viên hỗ trợ."},
    ]
    formatted = RAGSystem.build_history_context(history)
    assert "Khách hàng: Sản phẩm A giá bao nhiêu?" in formatted
    assert "AI: Dạ sản phẩm A có giá 500.000 VNĐ ạ." in formatted
    assert "Nhân viên CSKH: Chào bạn, mình là nhân viên hỗ trợ." in formatted


@pytest.mark.asyncio
async def test_rag_system_early_fallback():
    """Kiểm tra khi Retrieval không tìm thấy context phù hợp (threshold không đạt),

    hệ thống phải tự động trả về Fallback ngay lập tức mà không cần gọi LLM.
    """
    mock_vector_store = MagicMock()
    mock_vector_store.similarity_search_with_score.return_value = []

    rag_system = RAGSystem(vector_store=mock_vector_store)
    result = await rag_system.process_question("Câu hỏi về dịch vụ không hề tồn tại trong kho")

    assert result.is_fallback is True
    assert result.confidence_score == 0.0
    assert len(result.sources) == 0
    assert "chưa tìm thấy thông tin" in result.answer
    assert "nhân viên chăm sóc khách hàng" in result.answer

