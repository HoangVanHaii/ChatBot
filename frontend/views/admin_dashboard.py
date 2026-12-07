"""Admin Dashboard Module for Streamlit

Manages Knowledge Base documents, user accounts, system configuration,
and renders real-time visual analytics via Matplotlib and Pandas.
Equipped with modern card layouts, distinct section partitioning, and clean metrics.
"""

import io
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from services.api_client import APIClient


@st.cache_data(ttl=30, show_spinner=False)
def _fetch_analytics_cached(base_url: str, token: str) -> dict:
    """Tải dữ liệu analytics có cache 30 giây theo token người dùng."""
    client = APIClient(token=token)
    client.base_url = base_url
    return client.get_analytics()


@st.cache_data(ttl=15, show_spinner=False)
def _fetch_documents_cached(base_url: str, token: str) -> list:
    """Tải danh sách tài liệu có cache 15 giây theo token người dùng."""
    client = APIClient(token=token)
    client.base_url = base_url
    return client.list_documents()


@st.cache_data(ttl=15, show_spinner=False)
def _fetch_users_cached(base_url: str, token: str) -> list:
    """Tải danh sách người dùng có cache 15 giây theo token người dùng."""
    client = APIClient(token=token)
    client.base_url = base_url
    return client.list_users()


@st.cache_data(ttl=60, show_spinner=False)
def _render_pie_chart_png(success_count: int, fallback_count: int) -> bytes:
    """Vẽ biểu đồ tròn và cache ảnh PNG để tránh vẽ lại khi dữ liệu không đổi."""
    fig, ax = plt.subplots(figsize=(5, 3.8))
    labels = ["AI Xử Lý Thành Công", "Chuyển Tiếp CSKH (Fallback)"]
    sizes = [success_count, fallback_count]
    colors = ["#10b981", "#ef4444"]
    explode = (0.05, 0) if fallback_count > 0 else (0, 0)
    ax.pie(
        sizes,
        labels=labels,
        autopct="%1.1f%%",
        startangle=140,
        colors=colors,
        explode=explode,
        textprops={'fontsize': 10},
    )
    ax.axis("equal")
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


@st.cache_data(ttl=60, show_spinner=False)
def _render_daily_bar_chart_png(daily_items: tuple) -> bytes:
    """Vẽ biểu đồ cột theo ngày và cache ảnh PNG để tránh vẽ lại khi dữ liệu không đổi."""
    df_daily = pd.DataFrame(daily_items, columns=["date", "message_count"])
    fig, ax = plt.subplots(figsize=(5.8, 3.8))
    ax.bar(df_daily["date"], df_daily["message_count"], color="#3b82f6", width=0.5)
    ax.set_ylabel("Số lượng tin nhắn", fontsize=10)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.grid(axis='y', linestyle='--', alpha=0.3)
    plt.xticks(rotation=30, ha="right", fontsize=9)
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


def format_datetime_vn(iso_str: str) -> str:
    """Chuyển đổi chuỗi ISO timestamp sang giờ Việt Nam (UTC+7) hiển thị rõ ràng: DD/MM/YYYY HH:MM:SS."""
    if not iso_str:
        return "Chưa rõ"
    try:
        from datetime import datetime, timezone, timedelta
        clean_iso = str(iso_str).replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean_iso)
        if dt.tzinfo:
            vn_tz = timezone(timedelta(hours=7))
            dt = dt.astimezone(vn_tz)
        return dt.strftime("%d/%m/%Y %H:%M:%S")
    except Exception:
        return str(iso_str)[:19].replace("T", " ")


@st.fragment
def _render_admin_overview_tab(api: APIClient):
    """Tab 1: Tổng quan & Analytics (chạy độc lập trong fragment)."""
    head_col1, head_col2 = st.columns([4.5, 1])
    with head_col1:
        st.markdown("<h4 style='font-size: 16px; font-weight: 700; color: #0f172a; margin-bottom: 12px;'>📈 Chỉ Số Hiệu Năng & KPI Hệ Thống AI</h4>", unsafe_allow_html=True)
    with head_col2:
        st.button(
            "🔄 Làm mới",
            key="btn_refresh_analytics",
            on_click=_fetch_analytics_cached.clear,
            use_container_width=True,
        )

    try:
        analytics = _fetch_analytics_cached(api.base_url, api.token or "")
    except Exception as exc:
        st.error(f"Không thể tải báo cáo phân tích: {exc}")
        analytics = {}

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("💬 Tổng Tin Nhắn", analytics.get("total_messages", 0))
    col2.metric("📁 Phiên Hội Thoại", analytics.get("total_conversations", 0))
    col3.metric("🤖 Phản Hồi AI", analytics.get("total_ai_responses", 0))
    col4.metric("⚠️ Tỷ Lệ Fallback", f"{analytics.get('fallback_rate', 0.0)}%")
    col5.metric("🎯 Tỷ Lệ Giải Quyết", f"{analytics.get('ai_success_rate', 100.0)}%")

    st.divider()

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("<h5 style='font-size: 14px; font-weight: 700; color: #334155;'>🥧 Phân Bổ: AI Tự Động Giải Quyết vs Chuyển Tiếp CSKH</h5>", unsafe_allow_html=True)
        success_count = analytics.get("successful_ai_responses", 0)
        fallback_count = analytics.get("fallback_count", 0)

        if success_count == 0 and fallback_count == 0:
            st.info("Chưa có đủ dữ liệu phản hồi AI để vẽ biểu đồ.")
        else:
            st.image(_render_pie_chart_png(success_count, fallback_count), use_column_width=True)

    with chart_col2:
        st.markdown("<h5 style='font-size: 14px; font-weight: 700; color: #334155;'>📊 Tần Suất Tin Nhắn Khách Hàng Theo Ngày</h5>", unsafe_allow_html=True)
        daily_stats = analytics.get("messages_by_date", [])
        if not daily_stats:
            st.info("Chưa có dữ liệu tin nhắn theo ngày.")
        else:
            daily_items = tuple((d["date"], d["message_count"]) for d in daily_stats)
            st.image(_render_daily_bar_chart_png(daily_items), use_column_width=True)


@st.fragment
def _render_admin_docs_tab(api: APIClient):
    """Tab 2: Quản lý Tri thức (chạy độc lập trong fragment)."""
    if "kb_flash_message" in st.session_state:
        flash = st.session_state.pop("kb_flash_message")
        if flash.get("type") == "success":
            st.success(flash.get("text", ""))
        elif flash.get("type") == "warning":
            st.warning(flash.get("text", ""))
        elif flash.get("type") == "error":
            st.error(flash.get("text", ""))

    st.markdown("<h4 style='font-size: 16px; font-weight: 700; color: #0f172a; margin-bottom: 12px;'>📥 Trung Tâm Nạp Tri Thức (Ingestion Hub)</h4>", unsafe_allow_html=True)

    action_col1, action_col2 = st.columns(2, gap="medium")

    with action_col1:
        st.markdown(
            """
            <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 18px; margin-bottom: 12px;">
                <div style="font-weight: 700; color: #1e293b; font-size: 14px;">📤 Tải lên Tài liệu Mới (PDF, DOCX, TXT)</div>
                <div style="font-size: 12px; color: #64748b; margin-top: 2px;">Tài liệu sẽ được lưu tại MinIO và phân mảnh, nhúng vào FAISS Vector Store.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        uploaded_file = st.file_uploader(
            "Chọn tệp tài liệu:",
            type=["pdf", "docx", "txt"],
            key="admin_file_uploader",
        )
        category = st.text_input("Danh mục tài liệu:", value="Chính sách", key="doc_category")
        if st.button("🚀 Bắt đầu Nạp & Xử Lý Tài Liệu", type="primary", use_container_width=True):
            if uploaded_file is not None:
                try:
                    with st.spinner(f"⏳ Đang tải lên '{uploaded_file.name}' và kích hoạt pipeline xử lý... Vui lòng đợi trong giây lát..."):
                        content = uploaded_file.read()
                        res = api.upload_document(
                            file_bytes=content,
                            filename=uploaded_file.name,
                            category=category,
                        )
                    _fetch_documents_cached.clear()
                    _fetch_analytics_cached.clear()
                    fname = res.get('filename') or uploaded_file.name
                    doc_id = res.get('document_id')
                    st.session_state["kb_flash_message"] = {
                        "type": "success",
                        "text": f"🎉 **Đã tải lên thành công!** Tài liệu **{fname}** (Mã ID: `{doc_id}`) đang được lập chỉ mục vector trong nền.",
                    }
                    if doc_id:
                        st.session_state["highlight_doc_id"] = doc_id
                    st.toast(f"✅ Đã tải lên: {fname}!", icon="📤")
                    st.rerun()
                except Exception as exc:
                    st.error(f"❌ Không thể tải file: {exc}")
            else:
                st.warning("⚠️ Vui lòng chọn một file.")

    with action_col2:
        st.markdown(
            """
            <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 18px; margin-bottom: 12px;">
                <div style="font-weight: 700; color: #1e293b; font-size: 14px;">🌐 Thu Thập FAQ Từ Trang Web (Web Scraper)</div>
                <div style="font-size: 12px; color: #64748b; margin-top: 2px;">Tự động cào nội dung HTML, bóc tách văn bản và nạp vào kho tri thức RAG.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.session_state.pop("clear_scrape_url", False):
            st.session_state["scrape_url"] = ""

        faq_url = st.text_input("Nhập địa chỉ URL trang web FAQ:", placeholder="https://techmart.vn/faq", key="scrape_url")
        web_category = st.text_input("Danh mục web:", value="FAQ Web", key="web_category")
        if st.button("🔍 Bắt Đầu Thu Thập & Nhúng Web", use_container_width=True):
            if faq_url:
                scrape_status = None
                try:
                    with st.status(
                        "⏳ Đang kết nối URL và cào nội dung FAQ...",
                        expanded=True,
                    ) as scrape_status:
                        st.write("Đang tải và bóc tách nội dung trang web.")
                        res = api.scrape_url(url=faq_url, category=web_category)
                        scrape_status.update(
                            label="✅ Đã cào xong; tài liệu đang được lập chỉ mục trong nền.",
                            state="complete",
                            expanded=False,
                        )
                    _fetch_documents_cached.clear()
                    _fetch_analytics_cached.clear()
                    doc_title = res.get('filename') or 'Trang web FAQ'
                    doc_id = res.get('document_id')
                    st.session_state["kb_flash_message"] = {
                        "type": "success",
                        "text": f"🎉 **Đã cào dữ liệu web thành công!** Tài liệu **{doc_title}** (Mã ID: `{doc_id}`) đã được tiếp nhận và đang lập chỉ mục trong nền.",
                    }
                    st.session_state["highlight_doc_id"] = doc_id
                    st.session_state["clear_scrape_url"] = True
                    st.toast(f"✅ Đã cào web thành công: {doc_title}!", icon="🌐")
                    st.rerun()
                except Exception as exc:
                    if scrape_status is not None:
                        scrape_status.update(
                            label="❌ Cào dữ liệu FAQ thất bại.",
                            state="error",
                            expanded=True,
                        )
                    err_str = str(exc)
                    if "thu thập trước đó" in err_str:
                        import re
                        match = re.search(r"Document ID:\s*([a-f0-9\-]+)", err_str)
                        if match:
                            st.session_state["highlight_doc_id"] = match.group(1)
                        st.warning(f"ℹ️ {err_str} — Hệ thống đã tự động định vị tài liệu đã cào trong danh sách bên dưới.")
                    else:
                        st.error(f"❌ Không thể cào dữ liệu web: {exc}")
            else:
                st.warning("⚠️ Vui lòng nhập đường dẫn URL.")

    st.divider()

    d_head1, d_head2 = st.columns([4.5, 1])
    with d_head1:
        st.markdown("<h4 style='font-size: 16px; font-weight: 700; color: #0f172a; margin-bottom: 12px;'>📚 Kho Tài Liệu Tri Thức Hệ Thống</h4>", unsafe_allow_html=True)
    with d_head2:
        st.button(
            "🔄 Làm mới",
            key="btn_refresh_docs",
            on_click=_fetch_documents_cached.clear,
            use_container_width=True,
        )

    try:
        docs = _fetch_documents_cached(api.base_url, api.token or "")
    except Exception as exc:
        st.error(f"Lỗi tải danh sách tài liệu: {exc}")
        docs = []

    if not docs:
        st.info("Kho tri thức hiện chưa có tài liệu nào.")
    else:
        highlight_id = st.session_state.get("highlight_doc_id")
        for doc in docs:
            is_highlighted = bool(highlight_id and doc.get("id") == highlight_id)
            icon = "🌐" if doc.get("source_type") == "WEB" else "📄"
            title_name = doc.get("original_filename") or doc.get("filename") or "Tài liệu"
            file_type_badge = doc.get("file_type", "").upper()
            upload_time = format_datetime_vn(doc.get("upload_date"))
            status_text = doc.get("processing_status", "UNKNOWN")

            prefix = "⭐ [VỪA CẬP NHẬT] " if is_highlighted else ""
            expander_title = f"{prefix}{icon} {title_name} ({file_type_badge}) — 🕒 {upload_time} — [{status_text}]"

            with st.expander(expander_title, expanded=is_highlighted):
                if is_highlighted:
                    st.success("✨ Tài liệu này vừa được xử lý / định vị thành công và đã sẵn sàng phục vụ AI trả lời tư vấn!")
                d_col1, d_col2 = st.columns([3, 1])
                with d_col1:
                    st.markdown(f"**🕒 Thời gian tải lên / cào:** `{upload_time}`")
                    st.markdown(
                        f"**Danh mục:** `{doc.get('category')}` | "
                        f"**Nguồn:** `{'🌐 Website FAQ' if doc.get('source_type') == 'WEB' else '📤 Tải lên file'}` | "
                        f"**Dung lượng:** `{doc.get('file_size', 0) / 1024:.2f} KB`"
                    )
                    if doc.get("source_url"):
                        st.markdown(f"**🔗 Đường dẫn gốc (URL):** [{doc.get('source_url')}]({doc.get('source_url')})")
                    st.markdown(f"**Số phân đoạn (Chunks):** **{doc.get('chunks_count', 0)} đoạn**")
                    st.caption(f"Mã tài liệu (ID): `{doc.get('id')}` | SHA-256: `{doc.get('file_hash', '')[:24]}...`")
                    if doc.get("error_message"):
                        st.error(f"Chi tiết lỗi: {doc.get('error_message')}")
                with d_col2:
                    if st.button("🗑️ Xóa tài liệu", key=f"del_doc_{doc['id']}", type="secondary", use_container_width=True):
                        try:
                            with st.spinner("⏳ Đang xóa tài liệu khỏi hệ thống..."):
                                api.delete_document(doc["id"])
                            _fetch_documents_cached.clear()
                            _fetch_analytics_cached.clear()
                            st.session_state["kb_flash_message"] = {
                                "type": "success",
                                "text": "🗑️ **Đã xóa tài liệu khỏi hệ thống thành công!**",
                            }
                            st.toast("🗑️ Đã xóa tài liệu!", icon="✅")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"❌ Không thể xóa tài liệu: {exc}")


@st.fragment
def _render_admin_users_tab(api: APIClient):
    """Tab 3: Quản lý Người dùng (chạy độc lập trong fragment)."""
    if "user_flash_message" in st.session_state:
        flash = st.session_state.pop("user_flash_message")
        if flash.get("type") == "success":
            st.success(flash.get("text", ""))
        elif flash.get("type") == "error":
            st.error(flash.get("text", ""))

    st.markdown("<h4 style='font-size: 16px; font-weight: 700; color: #0f172a; margin-bottom: 12px;'>👥 Quản Lý Người Dùng & Phân Quyền (RBAC)</h4>", unsafe_allow_html=True)

    with st.expander("➕ Tạo tài khoản Nhân viên CSKH hoặc Quản trị viên mới", expanded=False):
        ucol1, ucol2 = st.columns(2)
        with ucol1:
            u_name = st.text_input("Họ và tên:", placeholder="Nguyễn Văn Hỗ Trợ", key="new_u_name")
            u_email = st.text_input("Email đăng nhập:", placeholder="nhanvien@example.com", key="new_u_email")
        with ucol2:
            u_pass = st.text_input("Mật khẩu ban đầu:", type="password", key="new_u_pass")
            u_role = st.selectbox("Vai trò hệ thống:", ["SUPPORT_STAFF", "ADMIN"], key="new_u_role")

        if st.button("✨ Tạo Tài Khoản Mới", type="primary", use_container_width=True):
            if u_name and u_email and u_pass:
                try:
                    api.create_user(full_name=u_name, email=u_email, password=u_pass, role=u_role)
                    _fetch_users_cached.clear()
                    st.session_state["user_flash_message"] = {
                        "type": "success",
                        "text": f"✅ Đã tạo thành công tài khoản {u_role}: {u_email}",
                    }
                    st.rerun()
                except Exception as exc:
                    st.error(f"❌ Không thể tạo tài khoản: {exc}")
            else:
                st.warning("⚠️ Vui lòng điền đầy đủ thông tin.")

    st.divider()

    u_head1, u_head2 = st.columns([4.5, 1])
    with u_head1:
        st.markdown("##### 📋 Danh sách người dùng trong hệ thống")
    with u_head2:
        st.button(
            "🔄 Làm mới",
            key="btn_refresh_users",
            on_click=_fetch_users_cached.clear,
            use_container_width=True,
        )

    try:
        users = _fetch_users_cached(api.base_url, api.token or "")
    except Exception as exc:
        st.error(f"Lỗi tải danh sách người dùng: {exc}")
        users = []

    if users:
        df_users = pd.DataFrame(users)[["id", "full_name", "email", "role", "is_active", "created_at"]]
        st.dataframe(df_users, use_container_width=True)


def render_admin_dashboard(api: APIClient, current_user: dict):
    """Bảng điều khiển Quản trị viên (Admin Dashboard)."""
    st.markdown(
        """
        <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px 24px; margin-bottom: 18px; box-shadow: 0 4px 16px -2px rgba(15, 23, 42, 0.04); text-align: center; display: flex; flex-direction: column; align-items: center; justify-content: center;">
            <h2 style="margin: 0; font-size: 20px; font-weight: 800; color: #0f172a; display: flex; align-items: center; justify-content: center; gap: 8px; text-align: center;">
                <span>⚙️</span> Trung Tâm Quản Trị Hệ Thống (Admin Control Center)
            </h2>
            <p style="margin: 6px 0 0 0; font-size: 13.5px; color: #64748b; text-align: center;">Theo dõi chỉ số KPI hội thoại, quản lý kho tri thức RAG (MinIO & FAISS) và phân quyền tài khoản người dùng.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_overview, tab_docs, tab_users = st.tabs([
        "📊 Tổng Quan & Phân Tích (Analytics)",
        "📚 Quản Lý Tri Thức (Knowledge Base)",
        "👥 Quản Lý Người Dùng & Nhân Viên",
    ])

    with tab_overview:
        _render_admin_overview_tab(api)

    with tab_docs:
        _render_admin_docs_tab(api)

    with tab_users:
        _render_admin_users_tab(api)
