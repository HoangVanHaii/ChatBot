"""MinIO Object Storage Service

Encapsulates all interactions with MinIO: bucket creation, file upload,
download, deletion, presigned URL generation, and metadata inspection.
"""

from io import BytesIO
import logging
from typing import BinaryIO, Dict, Optional, Tuple, Union
import uuid
from minio import Minio
from minio.error import S3Error
import urllib3

from app.core.config import get_settings
from app.core.exceptions import (
    ServiceUnavailableException,
    ValidationException,
    NotFoundException,
)

logger = logging.getLogger(__name__)


class MinIOStorageService:
    """Service độc lập quản lý Object Storage qua MinIO S3 API."""

    def __init__(self):
        self.settings = get_settings()
        self.bucket_name = self.settings.MINIO_BUCKET_NAME
        
        # Khởi tạo MinIO client
        try:
            self.client = Minio(
                endpoint=self.settings.MINIO_ENDPOINT,
                access_key=self.settings.MINIO_ACCESS_KEY,
                secret_key=self.settings.MINIO_SECRET_KEY,
                secure=self.settings.MINIO_SECURE,
                region=self.settings.MINIO_REGION,
                http_client=urllib3.PoolManager(
                    timeout=urllib3.Timeout(connect=5.0, read=30.0),
                    retries=urllib3.Retry(total=3, backoff_factor=0.5),
                ),
            )
        except Exception as exc:
            logger.error(f"Khởi tạo MinIO Client thất bại: {exc}")
            raise ServiceUnavailableException(
                message="Không thể kết nối đến hệ thống lưu trữ MinIO",
                details={"error": str(exc)},
            )

    def create_bucket_if_not_exists(self, bucket_name: Optional[str] = None) -> None:
        """Kiểm tra và tự động tạo bucket nếu chưa tồn tại."""
        target_bucket = bucket_name or self.bucket_name
        try:
            found = self.client.bucket_exists(target_bucket)
            if not found:
                self.client.make_bucket(target_bucket, location=self.settings.MINIO_REGION)
                logger.info(f"Đã tạo mới MinIO Bucket: '{target_bucket}'")
            else:
                logger.debug(f"MinIO Bucket '{target_bucket}' đã sẵn sàng.")
        except Exception as exc:
            logger.error(f"Lỗi kiểm tra/tạo bucket MinIO '{target_bucket}': {exc}")
            raise ServiceUnavailableException(
                message=f"Lỗi kết nối MinIO khi thao tác bucket '{target_bucket}'",
                details={"error": str(exc)},
            )

    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """Làm sạch tên file để tránh Path Traversal và ký tự không an toàn."""
        import re
        # Giữ lại chỉ ký tự chữ cái, số, dấu gạch ngang, gạch dưới và dấu chấm
        clean = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", filename)
        # Loại bỏ các dấu chấm liên tiếp tránh ../
        clean = re.sub(r"\.{2,}", ".", clean)
        return clean.strip("._") or "file"

    def build_object_key(self, document_id: uuid.UUID, original_filename: str) -> str:
        """Tạo object key an toàn theo chuẩn: documents/{document_id}/{safe_filename}."""
        safe_name = self.sanitize_filename(original_filename)
        return f"documents/{str(document_id)}/{safe_name}"

    def upload_file(
        self,
        file_data: Union[bytes, BinaryIO],
        object_key: str,
        content_type: str = "application/octet-stream",
        metadata: Optional[Dict[str, str]] = None,
    ) -> Tuple[str, int]:
        """Tải dữ liệu file lên MinIO.

        Trả về (object_key, file_size).
        """
        self.create_bucket_if_not_exists()

        if isinstance(file_data, bytes):
            data_bytes = file_data
            data_stream = BytesIO(data_bytes)
            file_size = len(data_bytes)
        else:
            file_data.seek(0, 2)
            file_size = file_data.tell()
            file_data.seek(0)
            data_stream = file_data

        if file_size > self.settings.max_upload_size_bytes:
            raise ValidationException(
                message=f"Dung lượng file ({file_size / (1024*1024):.2f}MB) vượt quá giới hạn tối đa {self.settings.MAX_UPLOAD_SIZE_MB}MB",
                details={"file_size": file_size, "limit": self.settings.max_upload_size_bytes},
            )

        try:
            self.client.put_object(
                bucket_name=self.bucket_name,
                object_name=object_key,
                data=data_stream,
                length=file_size,
                content_type=content_type,
                metadata=metadata or {},
            )
            logger.info(f"Đã tải file lên MinIO thành công: {object_key} ({file_size} bytes)")
            return object_key, file_size
        except S3Error as exc:
            logger.error(f"S3Error khi upload file lên MinIO ({object_key}): {exc}")
            raise ServiceUnavailableException(
                message="Lỗi lưu trữ dữ liệu lên MinIO",
                details={"s3_code": exc.code, "message": exc.message},
            )
        except Exception as exc:
            logger.error(f"Lỗi không xác định khi upload file lên MinIO: {exc}")
            raise ServiceUnavailableException(
                message="Không thể ghi file vào MinIO Object Storage",
                details={"error": str(exc)},
            )

    def download_file(self, object_key: str) -> bytes:
        """Tải file từ MinIO về dưới dạng bytes để DataLoader trích xuất nội dung."""
        try:
            response = self.client.get_object(self.bucket_name, object_key)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except S3Error as exc:
            if exc.code == "NoSuchKey":
                raise NotFoundException(
                    message=f"Không tìm thấy file trên MinIO với object key: {object_key}"
                )
            logger.error(f"S3Error khi download file từ MinIO ({object_key}): {exc}")
            raise ServiceUnavailableException(
                message="Lỗi khi truy xuất file từ MinIO",
                details={"s3_code": exc.code, "message": exc.message},
            )
        except Exception as exc:
            logger.error(f"Lỗi khi download file từ MinIO ({object_key}): {exc}")
            raise ServiceUnavailableException(
                message="Không thể đọc file từ MinIO Object Storage",
                details={"error": str(exc)},
            )

    def file_exists(self, object_key: str) -> bool:
        """Kiểm tra sự tồn tại của file trên MinIO."""
        try:
            self.client.stat_object(self.bucket_name, object_key)
            return True
        except S3Error as exc:
            if exc.code == "NoSuchKey":
                return False
            logger.error(f"Lỗi kiểm tra file tồn tại trên MinIO: {exc}")
            return False
        except Exception:
            return False

    def delete_file(self, object_key: str) -> bool:
        """Xóa file khỏi MinIO."""
        try:
            self.client.remove_object(self.bucket_name, object_key)
            logger.info(f"Đã xóa file khỏi MinIO: {object_key}")
            return True
        except S3Error as exc:
            logger.error(f"S3Error khi xóa file trên MinIO ({object_key}): {exc}")
            return False
        except Exception as exc:
            logger.error(f"Lỗi khi xóa file trên MinIO ({object_key}): {exc}")
            return False

    def get_file_metadata(self, object_key: str) -> Dict[str, Union[str, int]]:
        """Lấy metadata của object trên MinIO."""
        try:
            stat = self.client.stat_object(self.bucket_name, object_key)
            return {
                "size": stat.size,
                "content_type": stat.content_type,
                "last_modified": str(stat.last_modified),
                "etag": stat.etag,
            }
        except S3Error as exc:
            if exc.code == "NoSuchKey":
                raise NotFoundException(f"Không tìm thấy file: {object_key}")
            raise ServiceUnavailableException(f"Lỗi lấy metadata từ MinIO: {exc.message}")

    def generate_presigned_url(self, object_key: str, expires_seconds: int = 3600) -> str:
        """Tạo Presigned URL có thời hạn để tải trực tiếp file từ MinIO."""
        from datetime import timedelta
        try:
            url = self.client.presigned_get_object(
                bucket_name=self.bucket_name,
                object_name=object_key,
                expires=timedelta(seconds=expires_seconds),
            )
            return url
        except Exception as exc:
            logger.error(f"Lỗi tạo Presigned URL cho {object_key}: {exc}")
            raise ServiceUnavailableException(
                message="Không thể tạo liên kết tải file",
                details={"error": str(exc)},
            )

