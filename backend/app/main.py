"""FastAPI Main Application Entry Point

Configures lifespan, CORS, exception handlers, and API v1 routes.
"""

from contextlib import asynccontextmanager
import logging
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.db.database import check_database_health

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("app.main")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle event handler for FastAPI startup and shutdown."""
    logger.info(f"Khởi động ứng dụng {settings.APP_NAME} ({settings.APP_ENV})...")
    
    # 1. Cấu hình biến môi trường cho Gemini, LangChain & LangSmith
    settings.configure_environment_variables()
    
    # 2. Đảm bảo thư mục lưu trữ cục bộ tồn tại
    faiss_dir = Path(settings.FAISS_INDEX_PATH)
    faiss_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Đã chuẩn bị thư mục Vector Store: {faiss_dir.resolve()}")
    
    # 3. Kiểm tra kết nối cơ sở dữ liệu
    db_ok = await check_database_health()
    if db_ok:
        logger.info("Kết nối cơ sở dữ liệu PostgreSQL thành công.")
    else:
        logger.warning("Cảnh báo: Chưa thể kết nối PostgreSQL. Vui lòng kiểm tra DATABASE_URL hoặc service docker.")

    yield

    logger.info(f"Dừng ứng dụng {settings.APP_NAME}. Dọn dẹp tài nguyên...")


def create_application() -> FastAPI:
    """Tạo và cấu hình FastAPI instance."""
    app = FastAPI(
        title=f"{settings.APP_NAME} API",
        description="Hệ thống AI Customer Support Agent tự động dựa trên kiến trúc RAG, Google Gemini, FAISS và MinIO.",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Cấu hình CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Đăng ký tập trung Exception Handlers
    register_exception_handlers(app)

    # Đăng ký API Router với tiền tố /api
    app.include_router(api_v1_router, prefix="/api")

    @app.get("/health", tags=["Healthcheck"], summary="Kiểm tra trạng thái hệ thống")
    async def health_check():
        db_status = await check_database_health()
        return {
            "status": "healthy" if db_status else "degraded",
            "app_name": settings.APP_NAME,
            "environment": settings.APP_ENV,
            "database_connected": db_status,
        }

    @app.get("/", tags=["Root"], summary="Root endpoint")
    async def root():
        return {
            "message": f"Chào mừng đến với {settings.APP_NAME} API!",
            "documentation": "/docs",
            "version": "1.0.0",
        }

    return app


app = create_application()

