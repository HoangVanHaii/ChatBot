"""Document Management API Endpoints (Admin Only)"""

from typing import List, Optional
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_admin
from app.models.enums import DocumentProcessingStatus
from app.models.user import User
from app.schemas.document import (
    DocumentResponse,
    DocumentStatusResponse,
    DocumentUploadResponse,
    DocumentUpdate,
    WebScrapeRequest,
)
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Tải lên tài liệu Knowledge Base (Admin)",
)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="File tài liệu định dạng PDF, DOCX, TXT"),
    category: Optional[str] = Form(default="Chung", description="Danh mục phân loại tài liệu"),
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> DocumentUploadResponse:
    """Tải file lên MinIO, ghi metadata vào DB và chạy Ingestion Pipeline trong nền."""
    content = await file.read()
    doc_service = DocumentService(session)
    doc = await doc_service.upload_document(
        file_content=content,
        original_filename=file.filename or "unknown",
        uploaded_by=admin.id,
        category=category,
    )

    # Đưa tác vụ trích xuất và lập chỉ mục vào BackgroundTasks
    background_tasks.add_task(doc_service.process_document_pipeline, doc.id)

    return DocumentUploadResponse(
        document_id=doc.id,
        filename=doc.original_filename,
        file_type=doc.file_type,
        file_size=doc.file_size,
        processing_status=doc.processing_status,
        message="Tài liệu đã được tiếp nhận. Hệ thống đang tiến hành trích xuất và lập chỉ mục trong nền.",
    )


@router.post(
    "/scrape",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Cào dữ liệu FAQ từ URL website (Admin)",
)
async def scrape_faq(
    request: WebScrapeRequest,
    background_tasks: BackgroundTasks,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> DocumentUploadResponse:
    """Thu thập nội dung từ website FAQ, lưu bản snapshot và chạy pipeline trong nền."""
    doc_service = DocumentService(session)
    doc = await doc_service.scrape_and_ingest_url(
        url=request.url,
        category=request.category,
        uploaded_by=admin.id,
    )

    # Kích hoạt pipeline nền
    background_tasks.add_task(doc_service.process_document_pipeline, doc.id)

    return DocumentUploadResponse(
        document_id=doc.id,
        filename=doc.original_filename,
        file_type=doc.file_type,
        file_size=doc.file_size,
        processing_status=doc.processing_status,
        message="Đã thu thập dữ liệu web và bắt đầu lập chỉ mục trong nền.",
    )


@router.get(
    "",
    response_model=List[DocumentResponse],
    status_code=status.HTTP_200_OK,
    summary="Danh sách tài liệu Knowledge Base (Admin)",
)
async def list_documents(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    category: Optional[str] = Query(default=None),
    status_filter: Optional[DocumentProcessingStatus] = Query(default=None),
    search: Optional[str] = Query(default=None),
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> List[DocumentResponse]:
    """Lấy danh sách các tài liệu trong kho tri thức kèm bộ lọc."""
    doc_service = DocumentService(session)
    docs = await doc_service.doc_repo.list_documents(
        skip=skip, limit=limit, category=category, status=status_filter, search=search
    )
    results = []
    for d in docs:
        resp = DocumentResponse.model_validate(d)
        resp.chunks_count = len(d.chunks) if d.chunks else 0
        results.append(resp)
    return results


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    status_code=status.HTTP_200_OK,
    summary="Chi tiết tài liệu (Admin)",
)
async def get_document(
    document_id: uuid.UUID,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> DocumentResponse:
    """Lấy chi tiết một tài liệu kèm số lượng chunks."""
    doc_service = DocumentService(session)
    doc = await doc_service.doc_repo.get_with_chunks(document_id)
    if not doc:
        from app.core.exceptions import NotFoundException
        raise NotFoundException(f"Không tìm thấy tài liệu ID: {document_id}")

    resp = DocumentResponse.model_validate(doc)
    resp.chunks_count = len(doc.chunks) if doc.chunks else 0
    return resp


@router.get(
    "/{document_id}/status",
    response_model=DocumentStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Tra cứu tiến độ xử lý tài liệu",
)
async def get_document_status(
    document_id: uuid.UUID,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> DocumentStatusResponse:
    """Tra cứu trạng thái vòng đời xử lý tài liệu (PENDING, PROCESSING, COMPLETED, FAILED)."""
    doc_service = DocumentService(session)
    return await doc_service.get_document_status(document_id)


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_200_OK,
    summary="Xóa tài liệu đồng bộ MinIO, FAISS và Database (Admin)",
)
async def delete_document(
    document_id: uuid.UUID,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    """Xóa hoàn toàn tài liệu: Gỡ vectors khỏi FAISS, xóa file khỏi MinIO, và xóa bản ghi DB."""
    doc_service = DocumentService(session)
    await doc_service.delete_document(document_id)
    return {"success": True, "message": f"Đã xóa thành công tài liệu ID: {document_id}"}

