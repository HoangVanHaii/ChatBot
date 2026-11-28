"""Web FAQ Scraper Module with Anti-SSRF Security Protection

Safely crawls and extracts structured text from customer support / FAQ web pages.
Includes robust SSRF defense, timeouts, response size limits, and HTML parsing via BeautifulSoup4.
"""

import ipaddress
import logging
import socket
from typing import Dict, Optional, Tuple
from urllib.parse import urlparse
from bs4 import BeautifulSoup
import httpx

from app.ai.loaders.data_loader import DataLoader
from app.core.exceptions import ValidationException

logger = logging.getLogger(__name__)


class WebScraper:
    """Class thu thập dữ liệu web FAQ an toàn, chống tấn công SSRF."""

    MAX_PAGE_SIZE = 5 * 1024 * 1024  # 5MB giới hạn kích thước HTML
    REQUEST_TIMEOUT = 10.0            # 10 giây timeout

    @classmethod
    def validate_and_protect_ssrf(cls, url: str) -> Tuple[str, str]:
        """Kiểm tra tính hợp lệ của URL và ngăn chặn tấn công Server-Side Request Forgery (SSRF).

        Chặn các IP private, loopback, link-local, cloud metadata service (169.254.169.254).
        """
        if not url or not isinstance(url, str):
            raise ValidationException("URL không được để trống.")

        parsed = urlparse(url.strip())
        if parsed.scheme not in ("http", "https"):
            raise ValidationException(
                f"Giao thức URL '{parsed.scheme}' không hợp lệ. Chỉ chấp nhận 'http' hoặc 'https'."
            )

        hostname = parsed.hostname
        if not hostname:
            raise ValidationException("URL không chứa tên miền (hostname) hợp lệ.")

        # Chặn các tên miền cục bộ rõ ràng
        blocked_hosts = {"localhost", "127.0.0.1", "0.0.0.0", "host.docker.internal"}
        if hostname.lower() in blocked_hosts:
            raise ValidationException(
                f"Từ chối truy cập URL nội bộ ({hostname}) vì lý do an toàn bảo mật (SSRF)."
            )

        # Phân giải DNS và kiểm tra IP
        try:
            resolved_ips = socket.getaddrinfo(hostname, None)
        except socket.gaierror as exc:
            raise ValidationException(
                f"Không thể phân giải tên miền '{hostname}': {exc}"
            )

        for addr_info in resolved_ips:
            ip_str = addr_info[4][0]
            try:
                ip_obj = ipaddress.ip_address(ip_str)
                if (
                    ip_obj.is_private
                    or ip_obj.is_loopback
                    or ip_obj.is_link_local
                    or ip_obj.is_reserved
                    or ip_obj.is_multicast
                ):
                    logger.warning(
                        f"SSRF Attack Blocked: URL '{url}' giải giải ra IP nguy hiểm: {ip_str}"
                    )
                    raise ValidationException(
                        f"Truy cập bị chặn: Tên miền '{hostname}' trỏ về địa chỉ mạng nội bộ ({ip_str})."
                    )
            except ValueError:
                continue

        return parsed.geturl(), hostname

    async def scrape_website(self, url: str) -> Dict[str, str]:
        """Thu thập nội dung từ trang web FAQ với timeout và giới hạn dung lượng."""
        safe_url, hostname = self.validate_and_protect_ssrf(url)

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AICustomerSupportBot/1.0",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "vi,en-US;q=0.9,en;q=0.8",
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.REQUEST_TIMEOUT,
                follow_redirects=True,
                verify=True,
            ) as client:
                response = await client.get(safe_url, headers=headers)
                
                if response.status_code != 200:
                    raise ValidationException(
                        f"Không thể tải trang web. Mã trạng thái HTTP: {response.status_code}"
                    )

                content_type = response.headers.get("content-type", "")
                if "text/html" not in content_type and "application/xhtml" not in content_type:
                    raise ValidationException(
                        f"Nội dung trang web không phải là HTML (Content-Type: {content_type})."
                    )

                if len(response.content) > self.MAX_PAGE_SIZE:
                    raise ValidationException(
                        f"Kích thước trang web quá lớn (> {self.MAX_PAGE_SIZE // (1024*1024)}MB)."
                    )

                html_content = response.text

        except httpx.TimeoutException:
            raise ValidationException(f"Kết nối tới '{safe_url}' bị quá thời gian (Timeout).")
        except httpx.RequestError as exc:
            raise ValidationException(f"Lỗi khi gửi yêu cầu tới website: {str(exc)}")

        # Phân tích cú pháp HTML với BeautifulSoup4
        return self._extract_content_from_html(html_content, safe_url, hostname)

    def _extract_content_from_html(self, html: str, url: str, hostname: str) -> Dict[str, str]:
        """Loại bỏ thẻ rác và trích xuất cấu trúc văn bản FAQ."""
        soup = BeautifulSoup(html, "html.parser")

        # 1. Trích xuất tiêu đề trang
        title = ""
        if soup.title and soup.title.string:
            title = soup.title.string.strip()
        elif soup.h1:
            title = soup.h1.get_text(strip=True)
        else:
            title = f"FAQ từ {hostname}"

        # 2. Loại bỏ các thẻ không chứa nội dung chính
        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript", "svg", "form", "iframe"]):
            tag.decompose()

        # 3. Ưu tiên các khối nội dung chính nếu có thẻ ngữ nghĩa (main, article, faq container)
        main_content = (
            soup.find("main")
            or soup.find("article")
            or soup.find(class_=lambda c: c and any(w in c.lower() for w in ["faq", "help", "content", "support", "document"]))
            or soup.body
            or soup
        )

        # 4. Trích xuất văn bản từ các đoạn, danh sách và tiêu đề
        raw_text = main_content.get_text(separator="\n")
        cleaned_text = DataLoader.clean_text(raw_text)

        if not cleaned_text or len(cleaned_text) < 50:
            raise ValidationException(
                "Nội dung trang web sau khi trích xuất quá ngắn hoặc không có thông tin hữu ích."
            )

        summary = cleaned_text[:300] + ("..." if len(cleaned_text) > 300 else "")

        return {
            "title": title,
            "url": url,
            "content": cleaned_text,
            "content_summary": summary,
        }

