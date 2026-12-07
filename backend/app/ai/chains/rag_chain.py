"""RAG Chain Execution Module using LangChain LCEL and Google Gemini 2.5 Flash

Builds the structured generation chain grounded on retrieved context and conversation history.
"""

import logging
from typing import Any, Dict, Optional
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableSerializable

from app.ai.chains.prompt_templates import (
    RAG_PROMPT_TEMPLATE,
    RAG_STREAM_PROMPT_TEMPLATE,
    RAGOutput,
)
from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableException

logger = logging.getLogger(__name__)


def create_rag_chain() -> RunnableSerializable[Dict[str, Any], RAGOutput]:
    """Khởi tạo LangChain LCEL Runnable với ChatGoogleGenerativeAI (gemini-2.5-flash)

    và ràng buộc đầu ra cấu trúc RAGOutput.
    """
    settings = get_settings()

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        # Khởi tạo ChatGoogleGenerativeAI theo đúng yêu cầu công nghệ
        llm = ChatGoogleGenerativeAI(
            model=settings.GEMINI_CHAT_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
            temperature=0.2,  # Nhiệt độ thấp để giảm tối đa ảo giác (hallucination)
            max_output_tokens=1024,
            timeout=30.0,
        )

        # Sử dụng structured output của LangChain hỗ trợ bởi Gemini Function Calling / JSON schema
        structured_llm = llm.with_structured_output(RAGOutput)

        # Xây dựng LCEL chain: prompt | structured_llm
        chain = RAG_PROMPT_TEMPLATE | structured_llm
        return chain

    except Exception as exc:
        logger.error(f"Khởi tạo RAG Chain với Gemini thất bại: {exc}")
        raise ServiceUnavailableException(
            message="Không thể kết nối đến Google Gemini LLM API",
            details={"model": settings.GEMINI_CHAT_MODEL, "error": str(exc)},
        )


def create_streaming_rag_chain() -> RunnableSerializable[Dict[str, Any], str]:
    """Khởi tạo LangChain LCEL Runnable streaming văn bản với ChatGoogleGenerativeAI."""
    settings = get_settings()

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        llm = ChatGoogleGenerativeAI(
            model=settings.GEMINI_CHAT_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
            temperature=0.2,
            max_output_tokens=1024,
            timeout=30.0,
        )
        return RAG_STREAM_PROMPT_TEMPLATE | llm | StrOutputParser()

    except Exception as exc:
        logger.error(f"Khởi tạo Streaming RAG Chain với Gemini thất bại: {exc}")
        raise ServiceUnavailableException(
            message="Không thể kết nối đến Google Gemini LLM API",
            details={"model": settings.GEMINI_CHAT_MODEL, "error": str(exc)},
        )

