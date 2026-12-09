"""RAG System Orchestration Module

Core coordinator for Vector Retrieval, Prompt Construction, LLM Generation,
Source Citation Formatting, and Fallback / Human Handoff Decisions.
"""

from dataclasses import dataclass, field
import logging
import re
import threading
from typing import Any, Dict, List, Optional
import uuid

from app.ai.chains.prompt_templates import RAGOutput
from app.ai.chains.rag_chain import create_rag_chain, create_streaming_rag_chain
from app.ai.vectorstore.faiss_store import FAISSVectorStore, get_shared_faiss_store
from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Các mẫu câu giao tiếp xã giao / chào hỏi thông dụng để phản hồi tự nhiên, tránh kích hoạt nhầm Fallback
CONVERSATIONAL_INTENTS = {
    "greeting": {
        "patterns": [
            r"^(hi|hello|hey|alo|ê|hola|yo)(\s+.*)?$",
            r"^(xin\s+)?chào(\s+.*)?$",
            r"^(shop|ad|em|bạn)\s+ơi[\s!\.\?~]*$",
            r"^(good\s+(morning|afternoon|evening|day))[\s!\.\?~]*$",
        ],
        "response": (
            "Dạ, em chào Anh/Chị! Em là Trợ lý AI Chăm sóc Khách hàng của TechMart. "
            "Em có thể giúp gì cho Anh/Chị về thông tin sản phẩm, chính sách bảo hành, "
            "đổi trả, phương thức thanh toán, chương trình trả góp 0% hoặc giao hàng ạ?"
        ),
    },
    "identity": {
        "patterns": [
            r"^(bạn|em|mày|cậu)\s+(là\s+ai|tên\s+gì|làm\s+được\s+gì|tên\s+là\s+gì)[\s!\.\?~]*$",
            r"^who\s+are\s+you[\s!\.\?~]*$",
            r"^(bạn|em)\s+có\s+thể\s+(làm\s+gì|giúp\s+gì|hỗ\s+trợ\s+gì)(\s+.*)?$",
            r"^(bạn|em)\s+(giúp|hỗ\s+trợ|tư\s+vấn)(\s+gì)?(\s+được)?(\s+gì)?(\s+cho\s+(tui|tôi|mình|anh|chị|em))?(\s+vậy|\s+ạ)?[\s!\.\?~]*$",
            r"^giới\s+thiệu\s+(về\s+)?(bản\s+thân|bạn|em|techmart|shop|cửa\s+hàng)[\s!\.\?~]*$",
            r"^((shop|cửa\s+hàng|bên\s+mình|bên\s+bạn|công\s+ty|techmart)\s+)?(bán|kinh\s+doanh)\s+(gì|những\s+gì|mặt\s+hàng\s+gì|sản\s+phẩm\s+gì)(\s+vậy|\s+thế|\s+đó|\s+ạ)?[\s!\.\?~]*$",
        ],
        "response": (
            "Dạ, TechMart chuyên cung cấp các sản phẩm thiết bị công nghệ và điện tử chính hãng. "
            "Em là Trợ lý AI Hỗ trợ Khách hàng tự động của TechMart — "
            "em có thể giải đáp các thắc mắc về chính sách bảo hành đổi trả trong 30 ngày, "
            "hướng dẫn mua trả góp 0% qua thẻ tín dụng hoặc công ty tài chính, thông tin phí & "
            "thời gian giao hàng hỏa tốc, cũng như chính sách ưu đãi thành viên TechMember. "
            "Anh/Chị cần em hỗ trợ nội dung nào ạ?"
        ),
    },
    "wellness": {
        "patterns": [
            r"^(bạn|em)\s+(có\s+)?(khỏe|khoẻ)\s+không[\s!\.\?~]*$",
            r"^hôm\s+nay\s+(thế\s+nào|ra\s+sao|vui\s+không)[\s!\.\?~]*$",
            r"^how\s+are\s+you[\s!\.\?~]*$",
        ],
        "response": (
            "Dạ, em là AI nên lúc nào cũng tràn đầy năng lượng và sẵn sàng 24/7 để phục vụ Anh/Chị ạ! "
            "Hôm nay TechMart có thể hỗ trợ Anh/Chị thông tin gì ạ?"
        ),
    },
    "thanks": {
        "patterns": [
            r"^(cảm\s+ơn|cám\s+ơn|thanks|thank\s+you|tks|tkss)(\s+.*)?$",
            r"^ok\s+(cảm\s+ơn|thanks|nhé|nha|ạ).*$",
            r"^(tuyệt\s+vời|hay\s+quá|cảm\s+ơn\s+nhiều)[\s!\.\?~]*$",
        ],
        "response": (
            "Dạ không có chi ạ! Rất vui được hỗ trợ Anh/Chị. "
            "Nếu cần hỗ trợ thêm bất kỳ vấn đề gì, Anh/Chị cứ nhắn cho em nhé! Chúc Anh/Chị một ngày tốt lành và mua sắm vui vẻ tại TechMart!"
        ),
    },
    "goodbye": {
        "patterns": [
            r"^(tạm\s+biệt|bye|bye\s+bye|chào\s+nhé|hẹn\s+gặp\s+lại|gặp\s+lại\s+sau)(\s+.*)?$",
        ],
        "response": (
            "Dạ, cảm ơn Anh/Chị đã liên hệ với TechMart. "
            "Chúc Anh/Chị một ngày thật nhiều niềm vui và may mắn! Hẹn gặp lại Anh/Chị ạ."
        ),
    },
}


@dataclass
class SourceCitation:
    """Thông tin nguồn tài liệu trích dẫn đi kèm câu trả lời."""
    document_id: Optional[str]
    filename: str
    chunk_index: int
    content_excerpt: str
    similarity_score: float
    full_content: str = ""


@dataclass
class RAGResult:
    """Kết quả trả về hoàn chỉnh của hệ thống RAG cho một câu hỏi."""
    question: str
    answer: str
    is_fallback: bool
    confidence_score: float
    fallback_reason: Optional[str]
    sources: List[SourceCitation] = field(default_factory=list)


class RAGSystem:
    """Class điều phối toàn bộ luồng RAG từ Retrieval, Ranking, Prompting đến LLM Generation."""

    def __init__(
        self,
        vector_store: Optional[FAISSVectorStore] = None,
    ):
        self.settings = get_settings()
        self.vector_store = vector_store or get_shared_faiss_store()
        self._chain = None
        self._stream_chain = None
        self._chain_lock = threading.RLock()

    def _get_chain(self):
        """Khởi tạo lazy RAG Chain (thread-safe)."""
        if self._chain is None:
            with self._chain_lock:
                if self._chain is None:
                    self._chain = create_rag_chain()
        return self._chain

    def _get_stream_chain(self):
        """Khởi tạo lazy Streaming RAG Chain (thread-safe)."""
        if self._stream_chain is None:
            with self._chain_lock:
                if self._stream_chain is None:
                    self._stream_chain = create_streaming_rag_chain()
        return self._stream_chain

    def retrieve_context(
        self,
        question: str,
        top_k: Optional[int] = None,
        threshold: Optional[float] = None,
    ) -> List[SourceCitation]:
        """Truy xuất các chunk tài liệu liên quan từ FAISS Vector Store."""
        raw_results = self.vector_store.similarity_search_with_score(
            query=question,
            k=top_k or self.settings.TOP_K,
            threshold=threshold or self.settings.SIMILARITY_THRESHOLD,
        )

        citations: List[SourceCitation] = []
        for doc, score in raw_results:
            meta = doc.metadata or {}
            raw_content = doc.page_content.strip()
            excerpt = raw_content
            if len(excerpt) > 250:
                excerpt = excerpt[:250] + "..."

            citations.append(
                SourceCitation(
                    document_id=meta.get("document_id"),
                    filename=meta.get("source") or meta.get("filename") or "Tài liệu hệ thống",
                    chunk_index=meta.get("chunk_index", 0),
                    content_excerpt=excerpt,
                    similarity_score=score,
                    full_content=raw_content,
                )
            )

        return citations

    @staticmethod
    def build_history_context(recent_messages: Optional[List[Dict[str, str]]] = None) -> str:
        """Định dạng các tin nhắn gần nhất thành chuỗi hội thoại có cấu trúc."""
        if not recent_messages:
            return "Không có lịch sử trước đó."

        lines = []
        # Giới hạn tối đa 6 tin nhắn gần nhất để tránh tràn context token
        for msg in recent_messages[-6:]:
            sender = msg.get("sender_type", "USER")
            text = msg.get("message", "").strip()
            if sender.upper() in ("CUSTOMER", "USER"):
                lines.append(f"Khách hàng: {text}")
            elif sender.upper() in ("AI", "ASSISTANT"):
                lines.append(f"AI: {text}")
            elif sender.upper() in ("STAFF", "SUPPORT"):
                lines.append(f"Nhân viên CSKH: {text}")

        return "\n".join(lines) if lines else "Không có lịch sử trước đó."

    @staticmethod
    def check_conversational_query(text: str) -> Optional[str]:
        """Kiểm tra xem câu nói có phải là lời chào hỏi, xã giao, cảm ơn, giới thiệu (Chitchat) hay không.
        
        Nếu là Chitchat/giao tiếp xã giao, trả về phản hồi tự nhiên ngay mà không kích hoạt Fallback / tạo ticket.
        """
        clean_text = text.strip().lower()
        clean_text = re.sub(r"[\s!\.\?~,;:]+$", "", clean_text)

        # Nếu câu hỏi chứa từ khóa nghi vấn nghiệp vụ cụ thể, nhường cho RAG Pipeline xử lý
        question_keywords = [
            "thế nào", "bao nhiêu", "ở đâu", "bao lâu", "sao", "được không",
            "như thế nào", "điều kiện", "có bán", "mua", "giá", "chính sách"
        ]
        if any(kw in clean_text for kw in question_keywords):
            return None

        for intent, config in CONVERSATIONAL_INTENTS.items():
            for pattern in config["patterns"]:
                if re.match(pattern, clean_text, re.IGNORECASE):
                    return config["response"]
        return None

    async def process_question(
        self,
        question: str,
        conversation_id: Optional[uuid.UUID] = None,
        recent_messages: Optional[List[Dict[str, str]]] = None,
    ) -> RAGResult:
        """Quy trình xử lý câu hỏi của khách hàng:

        0. Chitchat Check: Nhận diện lời chào hỏi/xã giao để phản hồi tự nhiên, không coi là fallback.
        1. Retrieval: Tìm kiếm tri thức trong FAISS.
        2. Fallback check 1: Nếu không có chunk nào đạt ngưỡng -> Trả fallback ngay, không gọi LLM để tránh ảo giác.
        3. LLM Generation: Gửi context và câu hỏi tới Gemini 2.5 Flash qua LangChain.
        4. Fallback check 2: Nếu LLM xác nhận thiếu thông tin -> Kích hoạt Human Handoff.
        5. Trả kết quả kèm nguồn trích dẫn.
        """
        clean_question = question.strip()
        logger.info(f"RAG Processing câu hỏi: '{clean_question[:40]}...' | Conv: {conversation_id}")

        # 0. KIỂM TRA LỜI CHÀO HỎI / CHITCHAT XÃ GIAO (KHÔNG PHẢI FALLBACK)
        conversational_reply = self.check_conversational_query(clean_question)
        if conversational_reply:
            logger.info(f"Nhận diện ý định Chitchat/Chào hỏi cho câu: '{clean_question}'. Phản hồi trực tiếp.")
            return RAGResult(
                question=clean_question,
                answer=conversational_reply,
                is_fallback=False,
                confidence_score=1.0,
                fallback_reason=None,
                sources=[],
            )

        # 1. Truy xuất ngữ cảnh từ FAISS
        citations = self.retrieve_context(clean_question)

        # 2. KIỂM TRA NGƯỠNG RETRIEVAL (FALLBACK SỚM)
        if not citations:
            logger.warning(
                f"Không tìm thấy tài liệu phù hợp trong FAISS vượt qua ngưỡng {self.settings.SIMILARITY_THRESHOLD}. Chuyển sang Fallback."
            )
            return RAGResult(
                question=clean_question,
                answer=(
                    "Dạ, hệ thống chưa tìm thấy thông tin phù hợp trong cơ sở tri thức cho câu hỏi của Bạn. "
                    "Yêu cầu của Bạn đã được chuyển đến nhân viên chăm sóc khách hàng để được hỗ trợ chu đáo nhất."
                ),
                is_fallback=True,
                confidence_score=0.0,
                fallback_reason=f"Độ tương đồng tài liệu dưới ngưỡng {self.settings.SIMILARITY_THRESHOLD}",
                sources=[],
            )

        # Chuẩn bị context dạng chuỗi văn bản cho Prompt
        context_parts = []
        for idx, cite in enumerate(citations, 1):
            context_parts.append(
                f"[{idx}] (Nguồn: {cite.filename} | Độ khớp: {cite.similarity_score * 100:.1f}%):\n{cite.full_content or cite.content_excerpt}"
            )
        formatted_context = "\n\n".join(context_parts)

        # Chuẩn bị lịch sử hội thoại
        history_text = self.build_history_context(recent_messages)

        # 3. GỌI GEMINI 2.5 FLASH SINH CÂU TRẢ LỜI
        try:
            chain = self._get_chain()
            
            # Cấu hình LangSmith Tracing metadata
            run_config = {
                "run_name": "RAG_Customer_Support_Answer",
                "metadata": {
                    "conversation_id": str(conversation_id) if conversation_id else "unknown",
                    "project": self.settings.LANGCHAIN_PROJECT,
                    "top_sources_count": len(citations),
                },
            }

            output = await chain.ainvoke(
                {
                    "retrieved_context": formatted_context,
                    "conversation_history": history_text,
                    "user_question": clean_question,
                },
                config=run_config,
            )

            # Phòng ngừa trường hợp structured output trả về None hoặc dict
            if output is None:
                logger.warning("Gemini Structured Output trả về None. Kích hoạt fallback dự phòng.")
                return RAGResult(
                    question=clean_question,
                    answer=(
                        "Dạ, hệ thống chưa nhận diện được thông tin chắc chắn từ tài liệu cho câu hỏi này. "
                        "Yêu cầu của Bạn đang được chuyển tiếp tới nhân viên CSKH để hỗ trợ trực tiếp."
                    ),
                    is_fallback=True,
                    confidence_score=0.0,
                    fallback_reason="Gemini Structured Output trả về None.",
                    sources=citations,
                )

            if isinstance(output, dict):
                output = RAGOutput(**output)

            # 4. KIỂM TRA QUYẾT ĐỊNH FALLBACK TỪ LLM
            if getattr(output, "is_fallback", False):
                logger.info(f"Gemini LLM kích hoạt Human Handoff: {getattr(output, 'reason', None)}")
                return RAGResult(
                    question=clean_question,
                    answer=(
                        f"{output.answer}\n\n"
                        "*(Yêu cầu của Bạn đang được chuyển tiếp tới nhân viên CSKH để hỗ trợ trực tiếp)*"
                    ),
                    is_fallback=True,
                    confidence_score=getattr(output, "confidence_score", 0.0),
                    fallback_reason=getattr(output, "reason", None) or "LLM xác định nội dung trong tài liệu không đủ để kết luận.",
                    sources=citations,
                )

            # 5. CÂU TRẢ LỜI THÀNH CÔNG VỚI NGUỒN TRÍCH DẪN
            return RAGResult(
                question=clean_question,
                answer=output.answer,
                is_fallback=False,
                confidence_score=output.confidence_score,
                fallback_reason=None,
                sources=citations,
            )

        except Exception as exc:
            logger.error(f"Lỗi khi thực thi RAG Chain: {exc}", exc_info=True)
            # Phân biệt lỗi kỹ thuật với fallback nghiệp vụ
            raise

    async def stream_question(
        self,
        question: str,
        conversation_id: Optional[uuid.UUID] = None,
        recent_messages: Optional[List[Dict[str, str]]] = None,
    ):
        """Stream câu trả lời theo từng token bằng chain.astream(), giữ nguyên logic RAG & fallback."""
        clean_question = question.strip()
        logger.info(f"RAG Streaming câu hỏi: '{clean_question[:40]}...' | Conv: {conversation_id}")

        # 0. Chitchat Check
        conversational_reply = self.check_conversational_query(clean_question)
        if conversational_reply:
            yield {"type": "token", "content": conversational_reply}
            yield {
                "type": "done",
                "answer": conversational_reply,
                "is_fallback": False,
                "confidence_score": 1.0,
                "fallback_reason": None,
                "sources": [],
            }
            return

        # 1. Retrieval từ FAISS
        citations = self.retrieve_context(clean_question)

        # 2. Early Fallback nếu không có chunk đạt ngưỡng
        if not citations:
            fallback_msg = (
                "Dạ, hệ thống chưa tìm thấy thông tin phù hợp trong cơ sở tri thức cho câu hỏi của Bạn. "
                "Yêu cầu của Bạn đã được chuyển đến nhân viên chăm sóc khách hàng để được hỗ trợ chu đáo nhất."
            )
            yield {"type": "token", "content": fallback_msg}
            yield {
                "type": "done",
                "answer": fallback_msg,
                "is_fallback": True,
                "confidence_score": 0.0,
                "fallback_reason": f"Độ tương đồng tài liệu dưới ngưỡng {self.settings.SIMILARITY_THRESHOLD}",
                "sources": [],
            }
            return

        context_parts = [
            f"[{idx}] (Nguồn: {cite.filename} | Độ khớp: {cite.similarity_score * 100:.1f}%):\n{cite.full_content or cite.content_excerpt}"
            for idx, cite in enumerate(citations, 1)
        ]
        formatted_context = "\n\n".join(context_parts)
        history_text = self.build_history_context(recent_messages)

        stream_chain = self._get_stream_chain()
        run_config = {
            "run_name": "RAG_Customer_Support_Stream",
            "metadata": {
                "conversation_id": str(conversation_id) if conversation_id else "unknown",
                "project": self.settings.LANGCHAIN_PROJECT,
                "top_sources_count": len(citations),
            },
        }

        MARKER = "[[FALLBACK]]"
        prefix_buf = ""
        header_resolved = False
        is_fallback = False
        answer_chunks: List[str] = []

        async for chunk in stream_chain.astream(
            {
                "retrieved_context": formatted_context,
                "conversation_history": history_text,
                "user_question": clean_question,
            },
            config=run_config,
        ):
            text = chunk if isinstance(chunk, str) else getattr(chunk, "content", str(chunk))
            if not text:
                continue

            if not header_resolved:
                prefix_buf += text
                stripped = prefix_buf.lstrip()
                if len(stripped) < len(MARKER) and MARKER.startswith(stripped):
                    continue
                header_resolved = True
                if stripped.startswith(MARKER):
                    is_fallback = True
                    out_text = stripped[len(MARKER):].lstrip()
                else:
                    out_text = prefix_buf
                if out_text:
                    answer_chunks.append(out_text)
                    yield {"type": "token", "content": out_text}
            else:
                answer_chunks.append(text)
                yield {"type": "token", "content": text}

        if not header_resolved and prefix_buf:
            stripped = prefix_buf.lstrip()
            if stripped.startswith(MARKER):
                is_fallback = True
                out_text = stripped[len(MARKER):].lstrip()
            else:
                out_text = prefix_buf
            if out_text:
                answer_chunks.append(out_text)
                yield {"type": "token", "content": out_text}

        full_answer = "".join(answer_chunks).strip()
        if not full_answer:
            is_fallback = True
            full_answer = (
                "Dạ, hệ thống chưa nhận diện được thông tin chắc chắn từ tài liệu cho câu hỏi này. "
                "Yêu cầu của Bạn đang được chuyển tiếp tới nhân viên CSKH để hỗ trợ trực tiếp."
            )
            yield {"type": "token", "content": full_answer}
        elif is_fallback:
            suffix = "\n\n*(Yêu cầu của Bạn đang được chuyển tiếp tới nhân viên CSKH để hỗ trợ trực tiếp)*"
            full_answer += suffix
            yield {"type": "token", "content": suffix}

        top_score = max((c.similarity_score for c in citations), default=0.0)
        yield {
            "type": "done",
            "answer": full_answer,
            "is_fallback": is_fallback,
            "confidence_score": 0.0 if is_fallback else float(top_score),
            "fallback_reason": "LLM xác định nội dung trong tài liệu không đủ để kết luận." if is_fallback else None,
            "sources": citations,
        }


_shared_rag_lock = threading.RLock()
_shared_rag_system: Optional[RAGSystem] = None


def get_shared_rag_system() -> RAGSystem:
    """Trả về singleton RAGSystem dùng chung trong process (thread-safe)."""
    global _shared_rag_system
    if _shared_rag_system is None:
        with _shared_rag_lock:
            if _shared_rag_system is None:
                _shared_rag_system = RAGSystem(vector_store=get_shared_faiss_store())
    return _shared_rag_system

