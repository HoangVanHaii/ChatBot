"""Streamlit Frontend API Client Module

Handles HTTP REST communications with the FastAPI backend, authentication tokens,
file uploads, chat interactions, and admin operations.
Encapsulates detailed error handling and friendly Vietnamese error messages.
"""

import json
import os
from typing import Any, Dict, Iterator, List, Optional
import httpx
import streamlit as st

BACKEND_API_URL = os.getenv("BACKEND_API_URL", "http://localhost:8000/api/v1")


@st.cache_resource
def _get_shared_http_client() -> httpx.Client:
    """Tái sử dụng connection pool httpx.Client dùng chung, không lưu header/cookie theo user."""
    return httpx.Client(
        limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
        headers={"Accept": "application/json"},
    )


class APIClientException(Exception):
    """Custom Exception chứa thông báo lỗi tiếng Việt thân thiện và mã lỗi chuẩn xác."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        code: str = "Error",
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details or {}

    def __str__(self) -> str:
        return self.message


def parse_api_error(resp: httpx.Response) -> str:
    """Trích xuất thông báo lỗi chính xác từ response của FastAPI Backend."""
    status_code = resp.status_code
    try:
        data = resp.json()
        if isinstance(data, dict):
            # Cấu trúc lỗi tùy biến chuẩn của hệ thống: {"success": False, "error": {"code": "...", "message": "...", "details": ...}}
            if "error" in data and isinstance(data["error"], dict):
                err = data["error"]
                msg = err.get("message")
                if msg:
                    return msg

            # Cấu trúc lỗi mặc định của FastAPI: {"detail": "..."} hoặc {"detail": [...]}
            if "detail" in data:
                detail = data["detail"]
                if isinstance(detail, str):
                    return detail
                elif isinstance(detail, list):
                    err_msgs = []
                    for item in detail:
                        loc = item.get("loc", [])
                        field = loc[-1] if loc else "Dữ liệu"
                        msg = item.get("msg", "không hợp lệ")
                        err_msgs.append(f"{field}: {msg}")
                    return "; ".join(err_msgs)
    except Exception:
        pass

    # Thông báo lỗi mặc định theo HTTP Status Code
    fallback_messages = {
        400: "Yêu cầu không hợp lệ. Vui lòng kiểm tra lại thông tin gửi đi.",
        401: "Thông tin xác thực không chính xác hoặc phiên đăng nhập đã hết hạn.",
        403: "Bạn không có quyền thực hiện thao tác này.",
        404: "Không tìm thấy dữ liệu hoặc tài nguyên yêu cầu.",
        409: "Dữ liệu bị trùng lặp hoặc xung đột (ví dụ: email đã được sử dụng hoặc tài liệu đã tồn tại).",
        413: "Dung lượng file tải lên vượt quá giới hạn 10MB cho phép.",
        422: "Dữ liệu gửi lên không đúng định dạng quy định.",
        500: "Hệ thống máy chủ nội bộ gặp sự cố. Vui lòng thử lại sau.",
        502: "Cổng kết nối Backend gặp sự cố gián đoạn.",
        503: "Dịch vụ AI (Google Gemini) hoặc Cơ sở dữ liệu tạm thời không khả dụng.",
        504: "Hệ thống xử lý quá thời gian quy định (Timeout).",
    }
    return fallback_messages.get(status_code, f"Lỗi máy chủ (Mã HTTP {status_code})")


class APIClient:
    """Client kết nối tới RESTful API Backend với cơ chế xử lý lỗi chi tiết."""

    def __init__(self, token: Optional[str] = None):
        self.base_url = BACKEND_API_URL.rstrip("/")
        self.token = token
        self.headers = {"Accept": "application/json"}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"

    def set_token(self, token: str) -> None:
        """Cập nhật Bearer Token sau khi đăng nhập."""
        self.token = token
        self.headers["Authorization"] = f"Bearer {token}"

    def clear_token(self) -> None:
        """Xóa token khi đăng xuất."""
        self.token = None
        self.headers.pop("Authorization", None)

    def _request(
        self,
        method: str,
        path: str,
        timeout: float = 15.0,
        headers: Optional[Dict[str, str]] = None,
        **kwargs,
    ) -> Any:
        """Phương thức gửi HTTP Request trung tâm, tự động bắt và chuẩn hóa mọi lỗi ngoại lệ."""
        url = f"{self.base_url}{path}"
        req_headers = dict(self.headers)
        if headers:
            req_headers.update(headers)

        try:
            client = _get_shared_http_client()
            resp = client.request(
                method=method,
                url=url,
                timeout=timeout,
                headers=req_headers,
                **kwargs,
            )
            if resp.is_error:
                error_msg = parse_api_error(resp)
                raise APIClientException(
                    message=error_msg,
                    status_code=resp.status_code,
                )
            return resp.json()
        except httpx.ConnectError:
            raise APIClientException(
                message="Không thể kết nối tới máy chủ Backend (FastAPI). Vui lòng đảm bảo container Backend đang chạy.",
                status_code=503,
            )
        except httpx.TimeoutException:
            raise APIClientException(
                message="Hệ thống phản hồi quá thời gian quy định (Timeout). Vui lòng thử lại sau giây lát.",
                status_code=504,
            )
        except APIClientException:
            raise
        except Exception as exc:
            raise APIClientException(
                message=f"Đã xảy ra lỗi kết nối: {str(exc)}",
                status_code=500,
            )

    # --------------------------------------------------------------------------
    # AUTHENTICATION
    # --------------------------------------------------------------------------
    def register(self, email: str, full_name: str, password: str) -> Dict[str, Any]:
        """Đăng ký tài khoản khách hàng mới."""
        return self._request(
            method="POST",
            path="/auth/register",
            timeout=10.0,
            json={"email": email, "full_name": full_name, "password": password},
        )

    def login(self, email: str, password: str) -> Dict[str, Any]:
        """Đăng nhập và tự động lưu JWT Access Token."""
        data = self._request(
            method="POST",
            path="/auth/login",
            timeout=10.0,
            json={"email": email, "password": password},
        )
        if "access_token" in data:
            self.set_token(data["access_token"])
        return data

    def get_me(self) -> Dict[str, Any]:
        """Lấy thông tin người dùng hiện tại từ Token."""
        return self._request(method="GET", path="/auth/me", timeout=10.0)

    # --------------------------------------------------------------------------
    # CONVERSATIONS & CHAT
    # --------------------------------------------------------------------------
    def list_conversations(self) -> List[Dict[str, Any]]:
        """Lấy danh sách các cuộc hội thoại."""
        return self._request(method="GET", path="/conversations", timeout=10.0)

    def create_conversation(self, title: str = "Cuộc hội thoại mới") -> Dict[str, Any]:
        """Tạo cuộc hội thoại mới."""
        return self._request(
            method="POST",
            path="/conversations",
            timeout=10.0,
            json={"title": title},
        )

    def get_messages(self, conversation_id: str) -> List[Dict[str, Any]]:
        """Lấy lịch sử tin nhắn trong hội thoại."""
        return self._request(
            method="GET",
            path=f"/conversations/{conversation_id}/messages",
            timeout=10.0,
        )

    def send_chat(self, message: str, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        """Gửi câu hỏi tới AI Agent qua RAG pipeline."""
        payload = {"message": message}
        if conversation_id:
            payload["conversation_id"] = conversation_id

        return self._request(
            method="POST",
            path="/chat",
            timeout=60.0,
            json=payload,
        )

    def stream_chat(
        self,
        message: str,
        conversation_id: Optional[str] = None,
        result_meta: Optional[Dict[str, Any]] = None,
        timeout: float = 60.0,
    ) -> Iterator[str]:
        """Stream câu trả lời từ /chat/stream qua SSE, trả về từng đoạn văn bản."""
        url = f"{self.base_url}/chat/stream"
        payload: Dict[str, Any] = {"message": message}
        if conversation_id:
            payload["conversation_id"] = conversation_id

        req_headers = dict(self.headers)
        req_headers["Accept"] = "text/event-stream"
        client = _get_shared_http_client()
        received_done = False

        try:
            with client.stream(
                "POST",
                url,
                json=payload,
                headers=req_headers,
                timeout=timeout,
            ) as resp:
                if resp.is_error:
                    resp.read()
                    raise APIClientException(
                        message=parse_api_error(resp),
                        status_code=resp.status_code,
                    )

                for raw_line in resp.iter_lines():
                    if not raw_line:
                        continue
                    line = raw_line.strip()
                    if not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if not data_str:
                        continue
                    evt = json.loads(data_str)
                    ev_type = evt.get("event")
                    if ev_type == "meta" and result_meta is not None:
                        if evt.get("conversation_id"):
                            result_meta["conversation_id"] = evt["conversation_id"]
                    elif ev_type == "token":
                        chunk = evt.get("content", "")
                        if chunk:
                            yield chunk
                    elif ev_type == "done":
                        received_done = True
                        if result_meta is not None:
                            result_meta.update(evt)
                    elif ev_type == "error":
                        raise APIClientException(
                            message=evt.get("message", "Lỗi khi stream câu trả lời."),
                            status_code=500,
                        )
        except httpx.ConnectError:
            raise APIClientException(
                message="Không thể kết nối tới máy chủ Backend (FastAPI).",
                status_code=503,
            )
        except httpx.TimeoutException:
            raise APIClientException(
                message="Kết nối stream bị quá thời gian (Timeout). Vui lòng thử lại.",
                status_code=504,
            )
        except APIClientException:
            raise
        except Exception as exc:
            raise APIClientException(
                message=f"Kết nối stream bị gián đoạn: {str(exc)}",
                status_code=500,
            )

        if not received_done:
            raise APIClientException(
                message="Luồng phản hồi bị đứt giữa chừng trước khi hoàn tất.",
                status_code=502,
            )

    # --------------------------------------------------------------------------
    # DOCUMENTS & KNOWLEDGE BASE
    # --------------------------------------------------------------------------
    def list_documents(self) -> List[Dict[str, Any]]:
        """Lấy danh sách tài liệu Knowledge Base."""
        return self._request(method="GET", path="/documents", timeout=10.0)

    def upload_document(self, file_bytes: bytes, filename: str, category: str = "Chung") -> Dict[str, Any]:
        """Upload file tài liệu PDF, DOCX, TXT."""
        files = {"file": (filename, file_bytes, "application/octet-stream")}
        data = {"category": category}
        # Multipart form-data upload
        upload_headers = {"Authorization": self.headers.get("Authorization", "")}
        return self._request(
            method="POST",
            path="/documents/upload",
            timeout=40.0,
            headers=upload_headers,
            files=files,
            data=data,
        )

    def scrape_url(self, url: str, category: str = "FAQ Web") -> Dict[str, Any]:
        """Thu thập FAQ từ URL website."""
        return self._request(
            method="POST",
            path="/documents/scrape",
            timeout=30.0,
            json={"url": url, "category": category},
        )

    def delete_document(self, document_id: str) -> Dict[str, Any]:
        """Xóa tài liệu khỏi Knowledge Base."""
        return self._request(
            method="DELETE",
            path=f"/documents/{document_id}",
            timeout=10.0,
        )

    # --------------------------------------------------------------------------
    # SUPPORT TICKETS
    # --------------------------------------------------------------------------
    def list_tickets(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Lấy danh sách tickets hỗ trợ."""
        params = {}
        if status:
            params["status_filter"] = status
        return self._request(
            method="GET",
            path="/support/tickets",
            timeout=10.0,
            params=params,
        )

    def get_ticket(self, ticket_id: str) -> Dict[str, Any]:
        """Lấy chi tiết một ticket hỗ trợ theo ID."""
        return self._request(
            method="GET",
            path=f"/support/tickets/{ticket_id}",
            timeout=10.0,
        )

    def create_manual_ticket(self, conversation_id: str, subject: str, description: str) -> Dict[str, Any]:
        """Khách hàng chủ động tạo ticket yêu cầu gặp nhân viên."""
        return self._request(
            method="POST",
            path="/support/tickets",
            timeout=10.0,
            json={"conversation_id": conversation_id, "subject": subject, "description": description},
        )

    def assign_ticket(self, ticket_id: str) -> Dict[str, Any]:
        """Nhân viên nhận xử lý ticket."""
        return self._request(
            method="POST",
            path=f"/support/tickets/{ticket_id}/assign",
            timeout=10.0,
        )

    def reply_ticket(self, ticket_id: str, message: str) -> Dict[str, Any]:
        """Nhân viên CSKH trả lời khách hàng."""
        return self._request(
            method="POST",
            path=f"/support/tickets/{ticket_id}/reply",
            timeout=10.0,
            json={"message": message},
        )

    def update_ticket_status(self, ticket_id: str, status: str) -> Dict[str, Any]:
        """Cập nhật trạng thái ticket."""
        return self._request(
            method="PATCH",
            path=f"/support/tickets/{ticket_id}/status",
            timeout=10.0,
            json={"status": status},
        )

    # --------------------------------------------------------------------------
    # USERS & ANALYTICS
    # --------------------------------------------------------------------------
    def get_analytics(self) -> Dict[str, Any]:
        """Lấy báo cáo phân tích hiệu năng hệ thống (Admin)."""
        return self._request(method="GET", path="/analytics", timeout=10.0)

    def list_users(self) -> List[Dict[str, Any]]:
        """Lấy danh sách người dùng (Admin)."""
        return self._request(method="GET", path="/users", timeout=10.0)

    def create_user(self, full_name: str, email: str, password: str, role: str) -> Dict[str, Any]:
        """Tạo người dùng mới bởi Admin."""
        return self._request(
            method="POST",
            path="/users",
            timeout=10.0,
            json={"full_name": full_name, "email": email, "password": password, "role": role},
        )

    def update_user(self, user_id: str, is_active: Optional[bool] = None, role: Optional[str] = None) -> Dict[str, Any]:
        """Cập nhật trạng thái hoặc quyền người dùng."""
        payload = {}
        if is_active is not None:
            payload["is_active"] = is_active
        if role is not None:
            payload["role"] = role

        return self._request(
            method="PATCH",
            path=f"/users/{user_id}",
            timeout=10.0,
            json=payload,
        )

    # --------------------------------------------------------------------------
    # WEBSOCKET REALTIME HELPER
    # --------------------------------------------------------------------------
    def get_websocket_url(self, conversation_id: str) -> str:
        """Tạo URL WebSocket kết nối thời gian thực cho cuộc hội thoại."""
        ws_base = self.base_url.replace("http://", "ws://").replace("https://", "wss://")
        token_param = f"?token={self.token}" if self.token else ""
        return f"{ws_base}/ws/chat/{conversation_id}{token_param}"

    def get_staff_websocket_url(self) -> str:
        """Tạo URL WebSocket kết nối thời gian thực cho kênh thông báo Nhân viên CSKH."""
        ws_base = self.base_url.replace("http://", "ws://").replace("https://", "wss://")
        token_param = f"?token={self.token}" if self.token else ""
        return f"{ws_base}/ws/support/tickets{token_param}"
