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
    """Vẽ biểu đồ Donut hiện đại kèm tổng số ở tâm và cache ảnh PNG."""
    fig, ax = plt.subplots(figsize=(5.2, 3.8))
    fig.patch.set_facecolor("#ffffff")
    labels = [f"AI Giải Quyết ({success_count})", f"Chuyển CSKH ({fallback_count})"]
    sizes = [success_count, fallback_count]
    colors = ["#10b981", "#f43f5e"]
    wedges, texts, autotexts = ax.pie(
        sizes,
        labels=labels,
        autopct=lambda pct: f"{pct:.1f}%" if pct > 0 else "",
        startangle=140,
        colors=colors,
        pctdistance=0.76,
        wedgeprops={"width": 0.44, "edgecolor": "#ffffff", "linewidth": 2.5},
        textprops={"fontsize": 9.5, "color": "#1e293b"},
    )
    for autotext in autotexts:
        autotext.set_color("#ffffff")
        autotext.set_fontweight("bold")
        autotext.set_fontsize(9.5)
    total = success_count + fallback_count
    ax.text(0, 0.06, f"{total}", ha="center", va="center", fontsize=18, fontweight="bold", color="#0f172a")
    ax.text(0, -0.16, "Phản hồi AI", ha="center", va="center", fontsize=9, color="#64748b")
    ax.axis("equal")
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)
    return buf.getvalue()


@st.cache_data(ttl=60, show_spinner=False)
def _render_daily_bar_chart_png(daily_items: tuple) -> bytes:
    """Vẽ biểu đồ cột theo ngày kèm nhãn số liệu trên đỉnh cột và cache ảnh PNG."""
    df_daily = pd.DataFrame(daily_items, columns=["date", "message_count"])
    fig, ax = plt.subplots(figsize=(5.8, 3.8))
    fig.patch.set_facecolor("#ffffff")
    ax.set_facecolor("#ffffff")
    bars = ax.bar(df_daily["date"], df_daily["message_count"], color="#2563eb", width=0.46, zorder=3)
    max_val = max(df_daily["message_count"].max(), 1)
    ax.set_ylim(0, max_val * 1.22)
    for bar in bars:
        height = int(bar.get_height())
        ax.annotate(
            f"{height}",
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
            color="#1e3a8a",
        )
    ax.set_ylabel("Số lượng tin nhắn", fontsize=9.5, color="#334155")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#cbd5e1")
    ax.spines["bottom"].set_color("#cbd5e1")
    ax.grid(axis="y", linestyle="--", alpha=0.35, zorder=0)
    plt.xticks(rotation=25, ha="right", fontsize=9, color="#334155")
    plt.yticks(fontsize=9, color="#334155")
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="#ffffff")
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

    col1, col2, col3, col4, col5, col6 = st.columns(6)
    col1.metric("💬 Tổng Tin Nhắn", analytics.get("total_messages", 0))
    col2.metric("📁 Phiên Hội Thoại", analytics.get("total_conversations", 0))
    col3.metric("🤖 Phản Hồi AI", analytics.get("total_ai_responses", 0))
    col4.metric("⚠️ Tỷ Lệ Fallback", f"{analytics.get('fallback_rate', 0.0)}%")
    col5.metric("🎯 AI Thành Công", f"{analytics.get('ai_success_rate', 100.0)}%")
    col6.metric("✅ Ticket Đã Xử Lý", analytics.get("resolved_tickets_count", 0))

    st.divider()

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("<h3 style='font-size: 14.5px; font-weight: 700; color: #334155;'>🥧 Tỷ Lệ AI Tự Động Giải Quyết vs Chuyển Tiếp CSKH</h3>", unsafe_allow_html=True)
        success_count = analytics.get("successful_ai_responses", 0)
        fallback_count = analytics.get("fallback_count", 0)

        if success_count == 0 and fallback_count == 0:
            st.info("💡 Hệ thống đang sạch dữ liệu hội thoại. Hãy gửi tin nhắn ở màn hình Chat để biểu đồ cập nhật theo thời gian thực.")
        else:
            st.image(_render_pie_chart_png(success_count, fallback_count), use_column_width=True)

    with chart_col2:
        st.markdown("<h3 style='font-size: 14.5px; font-weight: 700; color: #334155;'>📊 Lưu Lượng Tin Nhắn Hệ Thống Theo Ngày</h3>", unsafe_allow_html=True)
        daily_stats = analytics.get("messages_by_date", [])
        if not daily_stats:
            st.info("💡 Chưa phát sinh tin nhắn mới trong ngày. Dữ liệu thống kê sẽ tự động hiển thị ngay khi có cuộc trò chuyện.")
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
        uploaded_files = st.file_uploader(
            "Chọn một hoặc nhiều tệp tài liệu:",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True,
            key="admin_file_uploader",
        )
        category = st.text_input("Danh mục tài liệu:", value="Chính sách", key="doc_category")
        if st.button("🚀 Bắt đầu Nạp & Xử Lý Tài Liệu", type="primary", use_container_width=True):
            if uploaded_files:
                ok_names = []
                err_msgs = []
                last_doc_id = None
                with st.spinner(f"⏳ Đang tải lên {len(uploaded_files)} tệp tài liệu và kích hoạt pipeline xử lý..."):
                    for uf in uploaded_files:
                        try:
                            content = uf.read()
                            res = api.upload_document(
                                file_bytes=content,
                                filename=uf.name,
                                category=category,
                            )
                            fname = res.get("filename") or uf.name
                            last_doc_id = res.get("document_id") or last_doc_id
                            ok_names.append(fname)
                        except Exception as exc:
                            err_msgs.append(f"{uf.name}: {exc}")
                _fetch_documents_cached.clear()
                _fetch_analytics_cached.clear()
                if ok_names and not err_msgs:
                    st.session_state["kb_flash_message"] = {
                        "type": "success",
                        "text": f"🎉 **Đã tải lên thành công {len(ok_names)} tài liệu:** {', '.join(ok_names)} (đang lập chỉ mục vector trong nền).",
                    }
                    if last_doc_id:
                        st.session_state["highlight_doc_id"] = last_doc_id
                    st.toast(f"✅ Đã tải lên {len(ok_names)} tài liệu!", icon="📤")
                    st.rerun()
                elif ok_names and err_msgs:
                    st.session_state["kb_flash_message"] = {
                        "type": "warning",
                        "text": f"✅ Thành công ({len(ok_names)}): {', '.join(ok_names)} | ⚠️ Bỏ qua/Lỗi: {'; '.join(err_msgs)}",
                    }
                    st.rerun()
                else:
                    st.error(f"❌ Không thể tải file: {'; '.join(err_msgs)}")
            else:
                st.warning("⚠️ Vui lòng chọn ít nhất một file.")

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
        st.info("Kho tri thức hiện chưa có tài liệu nào. Hãy tải tệp PDF/DOCX/TXT hoặc cào trang FAQ ở phía trên.")
    else:
        total_chunks = sum(int(d.get("chunks_count", 0)) for d in docs)
        ready_count = sum(1 for d in docs if d.get("processing_status") == "COMPLETED")
        pending_count = sum(1 for d in docs if d.get("processing_status") in ("PENDING", "PROCESSING"))

        sum_col, search_col = st.columns([2.4, 1.6])
        with sum_col:
            st.markdown(
                f"""
                <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 9px 14px; font-size: 13px; color: #334155; display: flex; flex-wrap: wrap; gap: 14px; align-items: center;">
                    <span>📄 <b>Tổng tài liệu:</b> {len(docs)}</span>
                    <span>🧩 <b>Phân đoạn Vector (FAISS):</b> {total_chunks} chunks</span>
                    <span style="color: #15803d; font-weight: 600;">✅ Sẵn sàng: {ready_count}/{len(docs)}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with search_col:
            doc_kw = st.text_input(
                "Tìm kiếm tài liệu",
                placeholder="🔍 Lọc nhanh theo tên file hoặc danh mục...",
                label_visibility="collapsed",
                key="admin_doc_search_kw",
            )

        if pending_count > 0:
            st.info(f"⏳ Hệ thống đang trích xuất văn bản & lập chỉ mục Vector cho {pending_count} tài liệu mới. Nhấn '🔄 Làm mới' sau vài giây để xem trạng thái COMPLETED.")

        filtered_docs = docs
        if doc_kw and doc_kw.strip():
            kw_low = doc_kw.strip().lower()
            filtered_docs = [
                d for d in docs
                if kw_low in str(d.get("original_filename") or d.get("filename") or "").lower()
                or kw_low in str(d.get("category") or "").lower()
            ]

        STATUS_BADGE_VI = {
            "COMPLETED": "🟢 SẴN SÀNG",
            "PROCESSING": "🟡 ĐANG XỬ LÝ",
            "PENDING": "🟡 CHỜ XỬ LÝ",
            "FAILED": "🔴 LỖI",
        }

        highlight_id = st.session_state.get("highlight_doc_id")
        for doc in filtered_docs:
            is_highlighted = bool(highlight_id and doc.get("id") == highlight_id)
            icon = "🌐" if doc.get("source_type") == "WEB" else "📄"
            title_name = doc.get("original_filename") or doc.get("filename") or "Tài liệu"
            file_type_badge = doc.get("file_type", "").upper()
            upload_time = format_datetime_vn(doc.get("upload_date"))
            raw_status = doc.get("processing_status", "UNKNOWN")
            status_label = STATUS_BADGE_VI.get(raw_status, raw_status)

            prefix = "⭐ [VỪA CẬP NHẬT] " if is_highlighted else ""
            expander_title = f"{prefix}{icon} {title_name} ({file_type_badge}) — {doc.get('chunks_count', 0)} chunks — [{status_label}]"

            with st.expander(expander_title, expanded=is_highlighted):
                if is_highlighted:
                    st.success("✨ Tài liệu này vừa được xử lý / định vị thành công và đã sẵn sàng phục vụ AI trả lời tư vấn!")
                d_col1, d_col2 = st.columns([3.2, 1])
                with d_col1:
                    st.markdown(
                        f"**🕒 Thời gian nạp:** `{upload_time}` | "
                        f"**Danh mục:** `{doc.get('category')}` | "
                        f"**Nguồn:** `{'🌐 Website FAQ' if doc.get('source_type') == 'WEB' else '📤 Tải lên file'}` | "
                        f"**Dung lượng:** `{doc.get('file_size', 0) / 1024:.2f} KB`"
                    )
                    if doc.get("source_url"):
                        st.markdown(f"**🔗 Đường dẫn gốc (URL):** [{doc.get('source_url')}]({doc.get('source_url')})")
                    st.markdown(f"**🧩 Số phân đoạn Vector (Chunks):** **{doc.get('chunks_count', 0)} đoạn** (`status={raw_status}`)")
                    if doc.get("content_summary"):
                        st.caption(f"📝 **Trích đoạn nội dung:** {doc.get('content_summary')}")
                    st.caption(f"Mã tài liệu (ID): `{doc.get('id')}` | SHA-256 chống trùng lặp: `{doc.get('file_hash', '')[:24]}...`")
                    if doc.get("error_message"):
                        st.error(f"Chi tiết lỗi: {doc.get('error_message')}")
                with d_col2:
                    if st.button("🗑️ Xóa tài liệu", key=f"del_doc_{doc['id']}", type="secondary", use_container_width=True):
                        try:
                            with st.spinner("⏳ Đang xóa đồng bộ khỏi MinIO, FAISS & PostgreSQL..."):
                                api.delete_document(doc["id"])
                            _fetch_documents_cached.clear()
                            _fetch_analytics_cached.clear()
                            st.session_state["kb_flash_message"] = {
                                "type": "success",
                                "text": "🗑️ **Đã xóa đồng bộ tài liệu khỏi MinIO, FAISS và PostgreSQL thành công!**",
                            }
                            st.toast("🗑️ Đã xóa tài liệu!", icon="✅")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"❌ Không thể xóa tài liệu: {exc}")


@st.fragment
def _render_admin_users_tab(api: APIClient, current_user: dict):
    """Tab 3: Quản lý Người dùng (chạy độc lập trong fragment)."""
    if "user_flash_message" in st.session_state:
        flash = st.session_state.pop("user_flash_message")
        if flash.get("type") == "success":
            st.success(flash.get("text", ""))
        elif flash.get("type") == "error":
            st.error(flash.get("text", ""))

    st.markdown("<h3 style='font-size: 16px; font-weight: 700; color: #0f172a; margin-bottom: 12px;'>👥 Quản Lý Người Dùng & Phân Quyền (RBAC)</h3>", unsafe_allow_html=True)

    act_u1, act_u2 = st.columns(2, gap="medium")
    with act_u1:
        with st.expander("➕ Tạo tài khoản Nhân viên CSKH hoặc Quản trị viên mới", expanded=False):
            u_name = st.text_input("Họ và tên:", placeholder="Nguyễn Văn Hỗ Trợ", key="new_u_name")
            u_email = st.text_input("Email đăng nhập:", placeholder="nhanvien@example.com", key="new_u_email")
            u_pass = st.text_input("Mật khẩu ban đầu (tối thiểu 6 ký tự):", type="password", key="new_u_pass")
            u_role = st.selectbox("Vai trò hệ thống:", ["SUPPORT_STAFF", "ADMIN", "CUSTOMER"], key="new_u_role")

            if st.button("✨ Tạo Tài Khoản Mới", type="primary", use_container_width=True):
                if u_name and u_email and u_pass:
                    try:
                        api.create_user(full_name=u_name.strip(), email=u_email.strip(), password=u_pass, role=u_role)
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

    try:
        users = _fetch_users_cached(api.base_url, api.token or "")
    except Exception as exc:
        st.error(f"Lỗi tải danh sách người dùng: {exc}")
        users = []

    with act_u2:
        with st.expander("🔧 Cập nhật Quyền hạn hoặc Khóa / Mở khóa Tài khoản", expanded=False):
            my_id = str(current_user.get("id", ""))
            editable_users = [u for u in users if str(u.get("id")) != my_id]
            if not editable_users:
                st.caption("Không có tài khoản khác để chỉnh sửa.")
            else:
                user_options = {f"{u.get('full_name')} ({u.get('email')})": u for u in editable_users}
                chosen_label = st.selectbox("Chọn tài khoản:", list(user_options.keys()), key="edit_target_user")
                target_u = user_options[chosen_label]
                roles_list = ["CUSTOMER", "SUPPORT_STAFF", "ADMIN"]
                curr_role_idx = roles_list.index(target_u.get("role")) if target_u.get("role") in roles_list else 0
                new_role = st.selectbox("Cập nhật vai trò:", roles_list, index=curr_role_idx, key="edit_u_role")
                new_active = st.checkbox("Cho phép tài khoản hoạt động (Bỏ tích để khóa)", value=bool(target_u.get("is_active", True)), key="edit_u_active")
                if st.button("💾 Lưu Thay Đổi Phân Quyền", use_container_width=True):
                    try:
                        api.update_user(user_id=target_u["id"], is_active=new_active, role=new_role)
                        _fetch_users_cached.clear()
                        st.session_state["user_flash_message"] = {
                            "type": "success",
                            "text": f"✅ Đã cập nhật tài khoản {target_u.get('email')} (Quyền: {new_role} | Trạng thái: {'Hoạt động' if new_active else 'Đã khóa'}).",
                        }
                        st.rerun()
                    except Exception as exc:
                        st.error(f"❌ Lỗi cập nhật: {exc}")

    st.divider()

    u_head1, u_head2 = st.columns([4.5, 1])
    with u_head1:
        st.markdown(f"##### 📋 Danh sách tài khoản trên hệ thống ({len(users)} tài khoản)")
    with u_head2:
        st.button(
            "🔄 Làm mới",
            key="btn_refresh_users",
            on_click=_fetch_users_cached.clear,
            use_container_width=True,
        )

    if users:
        ROLE_LABELS = {
            "ADMIN": "🔴 Quản trị viên (ADMIN)",
            "SUPPORT_STAFF": "🟡 Nhân viên CSKH (STAFF)",
            "CUSTOMER": "🟢 Khách hàng (CUSTOMER)",
        }
        rows = []
        for u in users:
            rows.append({
                "Họ và tên": u.get("full_name", ""),
                "Email đăng nhập": u.get("email", ""),
                "Vai trò hệ thống": ROLE_LABELS.get(u.get("role", ""), u.get("role", "")),
                "Trạng thái": "🟢 Đang hoạt động" if u.get("is_active") else "🔒 Đã khóa",
                "Ngày khởi tạo (Giờ VN)": format_datetime_vn(u.get("created_at", "")),
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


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
        _render_admin_users_tab(api, current_user)
