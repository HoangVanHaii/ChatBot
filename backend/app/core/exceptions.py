"""Custom Exceptions and FastAPI Exception Handlers

Encapsulates application errors, avoiding raw internal error leakage to clients.
"""

from typing import Any, Dict, Optional
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
import logging

logger = logging.getLogger(__name__)


class AppException(Exception):
    """Base Application Exception."""
    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class AuthenticationException(AppException):
    """Lỗi xác thực (sai mật khẩu, token hết hạn, không có token)."""
    def __init__(self, message: str = "Xác thực không thành công", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=status.HTTP_401_UNAUTHORIZED, details=details)


class AuthorizationException(AppException):
    """Lỗi phân quyền (không đủ quyền hạn truy cập tài nguyên)."""
    def __init__(self, message: str = "Bạn không có quyền thực hiện hành động này", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=status.HTTP_403_FORBIDDEN, details=details)


class NotFoundException(AppException):
    """Lỗi không tìm thấy bản ghi hoặc tài nguyên."""
    def __init__(self, message: str = "Tài nguyên không tồn tại", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=status.HTTP_404_NOT_FOUND, details=details)


class ConflictException(AppException):
    """Lỗi xung đột dữ liệu (email đã tồn tại, file trùng lặp)."""
    def __init__(self, message: str = "Dữ liệu bị trùng lặp hoặc xung đột", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=status.HTTP_409_CONFLICT, details=details)


class ValidationException(AppException):
    """Lỗi kiểm tra tính hợp lệ của dữ liệu đầu vào."""
    def __init__(self, message: str = "Dữ liệu không hợp lệ", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, details=details)


class ServiceUnavailableException(AppException):
    """Lỗi khi các dịch vụ bên ngoài (Gemini, MinIO, PostgreSQL, FAISS) không khả dụng."""
    def __init__(self, message: str = "Dịch vụ hiện không khả dụng. Vui lòng thử lại sau.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=status.HTTP_503_SERVICE_UNAVAILABLE, details=details)


class RAGException(AppException):
    """Lỗi phát sinh trong pipeline RAG (retrieval hoặc generation)."""
    def __init__(self, message: str = "Lỗi trong quá trình xử lý AI/RAG", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, details=details)


def register_exception_handlers(app: FastAPI) -> None:
    """Đăng ký các exception handler tập trung cho FastAPI app."""

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        logger.warning(
            f"AppException: {exc.message} | Path: {request.url.path} | Status: {exc.status_code}"
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {
                    "code": exc.__class__.__name__,
                    "message": exc.message,
                    "details": exc.details,
                },
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            f"Unhandled Exception: {str(exc)} | Path: {request.url.path}",
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error": {
                    "code": "InternalServerError",
                    "message": "Đã xảy ra lỗi nội bộ hệ thống. Vui lòng thử lại sau.",
                    "details": {},
                },
            },
        )

