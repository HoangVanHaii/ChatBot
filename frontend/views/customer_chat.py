"""Customer Chat Interface Module for Streamlit

Allows customers to converse with the RAG AI Agent, view cited knowledge sources,
review chat history, and seamlessly transition into 1-1 Live Chat with CSKH Staff.
Includes Shopee-style 5-minute inactivity countdown and instant handback to Bot AI.
"""

from datetime import datetime, timedelta, timezone
import html as html_lib
from typing import Any, Dict, List, Optional
import streamlit as st
from services.api_client import APIClient

VN_TZ = timezone(timedelta(hours=7))


def calculate_inactivity_countdown(messages):
    """Tính toán thời gian còn lại trước khi tự động đóng phiên (5 phút = 300 giây)."""
    if not messages:
        return 300, "05:00"

    last_msg = messages[-1]
    created_at_str = last_msg.get("created_at")
    if not created_at_str:
        return 300, "05:00"

    try:
        if created_at_str.endswith("Z"):
            created_at_str = created_at_str[:-1] + "+00:00"
        last_dt = datetime.fromisoformat(created_at_str)
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        now_dt = datetime.now(timezone.utc)
        elapsed = (now_dt - last_dt).total_seconds()
        remaining = max(0, int(300 - elapsed))
        mins = remaining // 60
        secs = remaining % 60
        return remaining, f"{mins:02d}:{secs:02d}"
    except Exception:
        return 300, "05:00"


def _load_more_messages(limit_key: str, step: int = 20) -> None:
    """Callback tăng số lượng tin nhắn hiển thị thêm 20 tin cũ."""
    st.session_state[limit_key] = st.session_state.get(limit_key, 20) + step


def _select_conversation(conv_id: str) -> None:
    """Callback chọn hội thoại trong sidebar."""
    st.session_state["active_conv_id"] = conv_id


def _set_injected_prompt(prompt_text: str) -> None:
    """Callback gán câu hỏi gợi ý nhanh."""
    st.session_state["injected_prompt"] = prompt_text


def _render_sources_box(sources: List[Dict[str, Any]], expanded: bool = True) -> None:
    """Hiển thị hộp nguồn tài liệu trích dẫn RAG trực quan kèm thanh độ khớp."""
    if not sources:
        return
    with st.expander(f"📚 Nguồn tài liệu tham khảo ({len(sources)} đoạn trích dẫn xác thực)", expanded=expanded):
        for idx, s in enumerate(sources, 1):
            score_pct = float(s.get("similarity_score", 0)) * 100
            badge_bg = "#dcfce7" if score_pct >= 70 else "#dbeafe"
            badge_fg = "#166534" if score_pct >= 70 else "#1e40af"
            safe_fname = html_lib.escape(str(s.get("filename") or "Tài liệu"))
            safe_excerpt = html_lib.escape(str(s.get("content_excerpt") or ""))
            chunk_idx = s.get("chunk_index", 0)
            st.markdown(
                f"""
                <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-left: 3.5px solid #2563eb; border-radius: 10px; padding: 10px 14px; margin-bottom: 8px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px; margin-bottom: 4px;">
                        <span style="font-size: 13px; font-weight: 700; color: #0f172a;">{idx}. 📄 {safe_fname} <span style="font-weight: 500; color: #64748b;">(Đoạn #{chunk_idx})</span></span>
                        <span style="background: {badge_bg}; color: {badge_fg}; font-size: 11.5px; font-weight: 700; padding: 2px 9px; border-radius: 12px;">Độ khớp: {score_pct:.1f}%</span>
                    </div>
                    <div style="font-size: 12.5px; color: #475569; font-style: italic; line-height: 1.45;">“{safe_excerpt}”</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def _render_welcome_starter_grid(key_prefix: str = "welcome") -> None:
    """Hiển thị màn hình chào mừng hiện đại kèm 4 chủ đề hỏi nhanh bám sát kho tri thức."""
    st.markdown(
        """
        <div style="background: linear-gradient(135deg, #eff6ff 0%, #f8fafc 100%); border: 1px solid #dbeafe; border-radius: 16px; padding: 22px 24px; margin: 6px 0 14px 0; text-align: center;">
            <div style="font-size: 28px; margin-bottom: 6px;">👋</div>
            <h3 style="margin: 0; font-size: 17px; font-weight: 800; color: #0f172a;">Xin chào! Em có thể hỗ trợ gì cho Anh/Chị hôm nay?</h3>
            <p style="margin: 6px auto 0 auto; max-width: 600px; font-size: 13px; color: #475569; line-height: 1.5;">
                Chọn nhanh một chủ đề phổ biến bên dưới hoặc nhập trực tiếp câu hỏi ở khung chat để nhận câu trả lời tức thì kèm trích dẫn tài liệu chính thức từ TechMart.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    w_col1, w_col2 = st.columns(2)
    with w_col1:
        st.button(
            "📦 Chính sách đổi trả & hoàn tiền trong 30 ngày?",
            key=f"{key_prefix}_card_1",
            use_container_width=True,
            on_click=_set_injected_prompt,
            args=("Chính sách đổi trả hàng và hoàn tiền tại TechMart quy định như thế nào?",),
        )
        st.button(
            "💳 Hướng dẫn mua trả góp 0% cần giấy tờ gì?",
            key=f"{key_prefix}_card_3",
            use_container_width=True,
            on_click=_set_injected_prompt,
            args=("Hướng dẫn mua trả góp 0% tại TechMart cần điều kiện và giấy tờ gì?",),
        )
    with w_col2:
        st.button(
            "🚚 Thời gian giao hàng hỏa tốc & biểu phí vận chuyển?",
            key=f"{key_prefix}_card_2",
            use_container_width=True,
            on_click=_set_injected_prompt,
            args=("Thời gian giao hàng hỏa tốc và chi phí vận chuyển của TechMart ra sao?",),
        )
        st.button(
            "💎 Quyền lợi hạng thẻ thành viên TechMember?",
            key=f"{key_prefix}_card_4",
            use_container_width=True,
            on_click=_set_injected_prompt,
            args=("Quyền lợi các hạng thẻ thành viên TechMember gồm những ưu đãi gì?",),
        )


def _render_messages_body(
    api: APIClient,
    active_conv_id: str,
    messages: Optional[List[Dict[str, Any]]] = None,
    hide_empty_hint: bool = False,
):
    """Hiển thị tối đa 20 tin nhắn gần nhất kèm nút Xem thêm (không xóa dữ liệu)."""
    if not active_conv_id:
        if not hide_empty_hint:
            _render_welcome_starter_grid("empty_no_conv")
        return

    if messages is None:
        try:
            messages = api.get_messages(active_conv_id)
        except Exception as exc:
            st.error(f"Lỗi tải tin nhắn: {exc}")
            messages = []

    if not messages:
        if not hide_empty_hint:
            _render_welcome_starter_grid(f"empty_{active_conv_id}")
        return

    limit_key = f"msg_limit_{active_conv_id}"
    msg_limit = st.session_state.get(limit_key, 20)
    total_msgs = len(messages)
    if total_msgs > msg_limit:
        remaining = total_msgs - msg_limit
        st.button(
            f"⬆️ Xem thêm tin nhắn cũ ({remaining} tin)",
            key=f"btn_load_more_{active_conv_id}",
            on_click=_load_more_messages,
            args=(limit_key, 20),
            use_container_width=True,
        )
        visible_messages = messages[-msg_limit:]
    else:
        visible_messages = messages

    last_ai_idx = -1
    for i, m in enumerate(visible_messages):
        if m.get("sender_type") == "AI" and not m.get("is_fallback", False):
            last_ai_idx = i
    saved_sources = st.session_state.get(f"conv_last_sources_{active_conv_id}", [])

    for idx_m, msg in enumerate(visible_messages):
        sender = msg.get("sender_type")
        text = msg.get("message", "")
        is_fallback = msg.get("is_fallback", False)
        time_str = format_conv_time(msg.get("created_at") or "")

        if sender == "CUSTOMER":
            with st.chat_message("user"):
                st.markdown(text)
        elif sender == "AI":
            with st.chat_message("assistant", avatar="🤖"):
                st.markdown(text)
                if is_fallback:
                    st.warning(
                        "⚠️ Hệ thống chưa tìm thấy thông tin phù hợp trong tài liệu. "
                        "Yêu cầu của bạn đã được chuyển đến nhân viên chăm sóc khách hàng (CSKH)."
                    )
                elif idx_m == last_ai_idx and saved_sources:
                    _render_sources_box(saved_sources, expanded=False)
        elif sender == "STAFF":
            with st.chat_message("assistant", avatar="👨‍💼"):
                safe_staff_txt = html_lib.escape(text).replace("\n", "<br>")
                time_pill = f'<span style="font-size: 11px; color: #64748b; margin-left: 6px;">{time_str}</span>' if time_str else ""
                st.markdown(
                    f"""
                    <div>
                        <span style="font-size: 11px; font-weight: 700; color: #166534; background: #dcfce7; padding: 2px 8px; border-radius: 12px; text-transform: uppercase; display: inline-block; margin-bottom: 4px;">
                            👨‍💼 Nhân viên CSKH Trực Tiếp
                        </span>{time_pill}
                        <div style="color: #14532d; font-size: 14.5px; line-height: 1.5;">{safe_staff_txt}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


@st.fragment(run_every=5)
def render_live_messages(api: APIClient, active_conv_id: str):
    """Tự động cập nhật tin nhắn mỗi 5 giây khi đang chờ/trò chuyện trực tiếp với nhân viên CSKH."""
    _render_messages_body(api, active_conv_id)


def format_conv_time(iso_str: str) -> str:
    """Format ISO timestamp sang giờ Việt Nam (UTC+7) gọn gàng (VD: 19:30 hoặc 14/11)."""
    if not iso_str:
        return ""
    try:
        if iso_str.endswith("Z"):
            iso_str = iso_str[:-1] + "+00:00"
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_vn = dt.astimezone(VN_TZ)
        now_vn = datetime.now(VN_TZ)
        if dt_vn.date() == now_vn.date():
            return dt_vn.strftime("%H:%M")
        return dt_vn.strftime("%d/%m")
    except Exception:
        return ""


def render_customer_chat(api: APIClient, current_user: dict):
    """Giao diện trò chuyện thông minh giữa Khách hàng và AI Agent / Nhân viên CSKH."""
    # 1. SIDEBAR - QUẢN LÝ DANH SÁCH CUỘC HỘI THOẠI (MODERN SAAS SIDEBAR)
    with st.sidebar:
        # B. NÚT BẮT ĐẦU CUỘC TRÒ CHUYỆN MỚI
        st.markdown('<div class="new-conv-wrapper"></div>', unsafe_allow_html=True)
        if st.button("➕ Bắt đầu cuộc trò chuyện mới", key="btn_new_conversation", use_container_width=True, type="primary"):
            try:
                new_conv = api.create_conversation("Cuộc trò chuyện mới")
                st.session_state["active_conv_id"] = new_conv["id"]
                st.rerun()
            except Exception as e:
                st.error(f"Lỗi tạo hội thoại: {e}")

        # Tải danh sách hội thoại từ Backend API
        try:
            conversations = api.list_conversations()
        except Exception as e:
            st.error(f"Không thể tải danh sách hội thoại: {e}")
            conversations = []

        # C. HEADER PHÂN VÙNG LỊCH SỬ TRÒ CHUYỆN
        total_conv_count = len(conversations)
        st.markdown(
            f"""
            <div class="conv-history-header">
                <div class="conv-history-title">
                    <svg aria-hidden="true" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color: #2563EB;">
                        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
                    </svg>
                    <span>LỊCH SỬ TRÒ CHUYỆN</span>
                </div>
                <span class="conv-count-badge">{total_conv_count}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Ô TÌM KIẾM CUỘC HỘI THOẠI (LỌC DANH SÁCH THỰC TẾ)
        search_kw = st.text_input(
            "Tìm kiếm cuộc hội thoại",
            placeholder="🔍 Tìm kiếm cuộc hội thoại...",
            label_visibility="collapsed",
            key="search_conv_kw",
        )

        # Lọc danh sách hội thoại theo từ khóa tìm kiếm
        filtered_convs = conversations
        if search_kw and search_kw.strip():
            kw = search_kw.strip().lower()
            filtered_convs = [c for c in conversations if kw in (c.get("title") or "").lower()]

        # Xác định conversation đang kích hoạt
        active_conv_id = st.session_state.get("active_conv_id")
        if not active_conv_id and conversations:
            active_conv_id = conversations[0]["id"]
            st.session_state["active_conv_id"] = active_conv_id

        # HIỂN THỊ DANH SÁCH ITEM HỘI THOẠI GỌN GÀNG
        if not conversations:
            st.markdown(
                """
                <div style="text-align: center; padding: 24px 8px; color: #94A3B8; font-size: 13px;">
                    💬 Chưa có cuộc hội thoại nào.<br>Nhấn nút phía trên để bắt đầu!
                </div>
                """,
                unsafe_allow_html=True,
            )
        elif not filtered_convs:
            st.markdown(
                """
                <div style="text-align: center; padding: 20px 8px; color: #94A3B8; font-size: 13px;">
                    🔍 Không tìm thấy cuộc hội thoại phù hợp.
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            for conv in filtered_convs:
                conv_id = conv["id"]
                raw_title = conv.get("title") or "Cuộc hội thoại"
                status = conv.get("status", "ACTIVE")
                updated_at_str = conv.get("updated_at") or conv.get("created_at") or ""
                time_badge = format_conv_time(updated_at_str)

                # Icon phân biệt trạng thái hỗ trợ
                status_icon = "⏳" if status == "WAITING" else ("👨‍💼" if status == "IN_PROGRESS" else "💬")

                is_active = (str(active_conv_id) == str(conv_id))
                marker_class = "conv-active-marker" if is_active else "conv-inactive-marker"

                # Label hiển thị thuần túy dạng Text tên hội thoại, không kèm ngày tháng làm dài chữ
                btn_label = f"{status_icon}  {raw_title}"

                # Cắm marker div vô hình để CSS định dạng đúng item active/inactive
                st.markdown(f'<div class="{marker_class}"></div>', unsafe_allow_html=True)
                st.button(
                    btn_label,
                    key=f"conv_{conv_id}",
                    help=f"{raw_title} ({time_badge})" if time_badge else raw_title,
                    use_container_width=True,
                    disabled=is_active,
                    on_click=_select_conversation,
                    args=(conv_id,),
                )

    # 2. KIỂM TRA TRẠNG THÁI SUPPORT TICKET CỦA HỘI THOẠI NÀY
    active_ticket = None
    if active_conv_id:
        try:
            tickets = api.list_tickets()
            active_ticket = next(
                (t for t in tickets if str(t.get("conversation_id")) == str(active_conv_id) and t.get("status") in ["WAITING", "IN_PROGRESS"]),
                None
            )
        except Exception:
            active_ticket = None

    # Lấy danh sách tin nhắn 1 lần (tránh gọi lặp khi đang ở chế độ WAITING)
    ticket_status = active_ticket.get("status") if active_ticket else None
    is_handoff_active = ticket_status in ["WAITING", "IN_PROGRESS"]
    messages = []
    if active_conv_id and ticket_status != "WAITING":
        try:
            messages = api.get_messages(active_conv_id)
        except Exception:
            messages = []

    # 3. HEADER ĐIỀU KHIỂN & BANNER (CĂN GIỮA) — sticky
    # Xác định nội dung banner dựa trên trạng thái ticket
    _banner_html = ""
    _btn_action = None  # "end_staff" | "cancel_wait" | "request_cskh"

    if active_ticket and active_ticket.get("status") == "IN_PROGRESS":
        remaining_secs, countdown_str = calculate_inactivity_countdown(messages)
        if remaining_secs <= 0:
            try:
                api.update_ticket_status(active_ticket["id"], "RESOLVED")
                st.toast("⏱️ Đã hết 5 phút không có phản hồi, cuộc trò chuyện trực tiếp tự động kết thúc và trả về cho Trợ lý AI.")
                st.rerun()
            except Exception:
                pass
        _banner_html = f'<div style="background: linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%); border: 1px solid #10b981; border-radius: 10px; padding: 8px 14px; margin-top: 6px;"><div style="display: flex; align-items: center; gap: 6px;"><span class="pulse-circle"></span><span style="font-weight: 700; color: #065f46; font-size: 13px;">Đang trò chuyện trực tiếp với Nhân viên CSKH</span></div><div style="font-size: 11.5px; color: #047857; margin-top: 3px;">⏳ Tự động kết thúc sau: <b style="color: #b91c1c;">{countdown_str}</b></div></div>'
        _btn_action = "end_staff"

    elif active_ticket and active_ticket.get("status") == "WAITING":
        _banner_html = '<div style="background: linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%); border: 1px solid #fde68a; border-radius: 10px; padding: 8px 14px; margin-top: 6px;"><div style="font-weight: 700; color: #92400e; font-size: 13px;">⏳ Đang chờ nhân viên CSKH tiếp nhận...</div><div style="font-size: 11.5px; color: #b45309; margin-top: 2px;">Nhân viên sẽ tham gia đoạn chat ngay!</div></div>'
        _btn_action = "cancel_wait"

    else:
        _banner_html = '<div style="display: flex; align-items: center; gap: 6px; margin-top: 6px;"><span class="pulse-circle"></span><span style="font-size: 12.5px; font-weight: 600; color: #334155;">🟢 Trợ lý AI đang sẵn sàng hỗ trợ bạn 24/7</span></div>'
        _btn_action = "request_cskh"

    st.markdown(
        f'<div class="chat-sticky-header">'
        f'<div style="display: flex; align-items: center; justify-content: center; gap: 8px;">'
        f'<span style="font-size: 20px;">🤖</span>'
        f'<span style="font-size: 17px; font-weight: 800; color: #0f172a;">Trợ Lý AI Chăm Sóc Khách Hàng TechMart</span>'
        f'</div>'
        f'<p style="margin: 3px 0 0 0; font-size: 12.5px; color: #64748b; text-align: center;">Hỏi đáp tự động thông minh hoặc trò chuyện trực tiếp 1-1 với nhân viên CSKH khi cần.</p>'
        f'{_banner_html}'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Nút hành động (phải dùng st.button riêng vì HTML button không trigger Streamlit)
    if _btn_action == "end_staff":
        col_reload, col_action = st.columns([1, 1])
        with col_reload:
            st.button("🔄 Làm mới", use_container_width=True, help="Tải lại tin nhắn mới nhất")
        with col_action:
            if st.button("🛑 Kết thúc gặp nhân viên", type="secondary", use_container_width=True, help="Đóng hỗ trợ trực tiếp"):
                try:
                    api.update_ticket_status(active_ticket["id"], "RESOLVED")
                    st.success("✅ Đã kết thúc phiên hỗ trợ!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"❌ {exc}")

    elif _btn_action == "cancel_wait":
        col_reload, col_action = st.columns([1, 1])
        with col_reload:
            st.button("🔄 Làm mới", use_container_width=True, help="Tải lại tin nhắn mới nhất")
        with col_action:
            if st.button("🤖 Quay lại Bot AI", type="secondary", use_container_width=True, help="Hủy chờ nhân viên"):
                try:
                    api.update_ticket_status(active_ticket["id"], "RESOLVED")
                    st.success("✅ Đã chuyển lại cho Trợ lý AI!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"❌ {exc}")

    else:
        col_reload, col_cskh = st.columns([1, 1])
        with col_reload:
            st.button("🔄 Làm mới", use_container_width=True, help="Tải lại tin nhắn mới nhất")
        with col_cskh:
            if st.button("🆘 Gặp nhân viên CSKH", type="primary", use_container_width=True, help="Chuyển tiếp yêu cầu trực tiếp"):
                try:
                    target_conv_id = active_conv_id
                    if not target_conv_id:
                        new_c = api.create_conversation("Yêu cầu hỗ trợ CSKH trực tiếp")
                        target_conv_id = new_c["id"]
                        st.session_state["active_conv_id"] = target_conv_id

                    api.create_manual_ticket(
                        conversation_id=target_conv_id,
                        subject="Khách hàng yêu cầu hỗ trợ trực tiếp",
                        description="Khách hàng bấm nút yêu cầu nhân viên CSKH từ giao diện chat.",
                    )
                    st.success("✅ Đã gửi yêu cầu tới Nhân viên CSKH!")
                    st.rerun()
                except Exception as exc:
                    st.warning(f"⚠️ {exc}")

    # JavaScript: giữ header + nút CSKH cố định khi scroll
    st.components.v1.html("""
<script>
(function(){
    var doc = window.parent.document;
    function initFixedHeader(){
        var hdr = doc.querySelector('.chat-sticky-header');
        if(!hdr || hdr.dataset.fixedInit) return;
        hdr.dataset.fixedInit = '1';
        var scrollBox = hdr.closest('.stMainBlockContainer');
        if(!scrollBox) return;
        var hdrWrap = hdr.closest('.stElementContainer');
        var btnWrap = hdrWrap ? hdrWrap.nextElementSibling : null;
        var totalH = 0;
        function onScroll(){
            var boxRect = scrollBox.getBoundingClientRect();
            var anchor = hdrWrap || hdr;
            var anchorNatural = anchor.offsetTop;
            var p = anchor.offsetParent;
            while(p && p !== scrollBox){ anchorNatural += p.offsetTop; p = p.offsetParent; }
            if(scrollBox.scrollTop > anchorNatural - 2){
                if(!hdr.classList.contains('is-fixed')){
                    hdr.classList.add('is-fixed');
                    hdr.style.top = boxRect.top + 'px';
                    hdr.style.left = (boxRect.left + 8) + 'px';
                    hdr.style.width = (boxRect.width - 20) + 'px';
                    totalH = hdr.offsetHeight;
                    if(btnWrap){
                        btnWrap.style.position = 'fixed';
                        btnWrap.style.top = (boxRect.top + totalH + 4) + 'px';
                        btnWrap.style.left = (boxRect.left + 8) + 'px';
                        btnWrap.style.width = (boxRect.width - 20) + 'px';
                        btnWrap.style.zIndex = '998';
                        btnWrap.style.background = '#ffffff';
                        btnWrap.style.borderRadius = '0 0 10px 10px';
                        btnWrap.style.padding = '4px 8px 8px 8px';
                        btnWrap.style.boxShadow = '0 4px 12px rgba(0,0,0,0.06)';
                        totalH += btnWrap.offsetHeight + 4;
                    }
                    if(hdrWrap) hdrWrap.style.minHeight = totalH + 'px';
                }
            } else {
                if(hdr.classList.contains('is-fixed')){
                    hdr.classList.remove('is-fixed');
                    hdr.style.top=''; hdr.style.left=''; hdr.style.width='';
                    if(btnWrap){
                        btnWrap.style.position=''; btnWrap.style.top='';
                        btnWrap.style.left=''; btnWrap.style.width='';
                        btnWrap.style.zIndex=''; btnWrap.style.background='';
                        btnWrap.style.borderRadius=''; btnWrap.style.padding='';
                        btnWrap.style.boxShadow='';
                    }
                    if(hdrWrap) hdrWrap.style.minHeight = '';
                }
            }
        }
        scrollBox.addEventListener('scroll', onScroll, {passive:true});
        onScroll();
    }
    setTimeout(initFixedHeader, 800);
    var mo = new MutationObserver(function(){ setTimeout(initFixedHeader, 500); });
    mo.observe(doc.body, {childList:true, subtree:true});
})();
</script>
""", height=0)

    # WebSocket Realtime Component ngầm (chỉ phát chuông âm thanh)
    if active_conv_id:
        ws_token = api.token or st.session_state.get("auth_token") or ""
        st.components.v1.html(
            f"""
            <script>
                (function() {{
                    try {{
                        const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
                        let host = 'localhost';
                        try {{
                            host = window.parent.location.hostname || window.location.hostname || 'localhost';
                        }} catch(e) {{
                            host = window.location.hostname || 'localhost';
                        }}
                        const wsUrl = proto + '//' + host + ':8000/api/v1/ws/chat/{active_conv_id}?token=' + encodeURIComponent("{ws_token}");
                        const pWin = window.parent || window;
                        if (pWin.__chatWs && pWin.__chatWsUrl === wsUrl && pWin.__chatWs.readyState <= 1) {{
                            return;
                        }}
                        if (pWin.__chatWsReconnectTimer) {{
                            clearTimeout(pWin.__chatWsReconnectTimer);
                            pWin.__chatWsReconnectTimer = null;
                        }}
                        if (pWin.__chatWs) {{
                            try {{ pWin.__chatWs.close(); }} catch(e) {{}}
                        }}
                        pWin.__chatWsUrl = wsUrl;

                        function connectChatWs() {{
                            if (pWin.__chatWsUrl !== wsUrl) return;
                            if (pWin.__chatWs && pWin.__chatWs.readyState <= 1) return;
                            const ws = new WebSocket(wsUrl);
                            pWin.__chatWs = ws;

                            ws.onmessage = function(event) {{
                                try {{
                                    const data = JSON.parse(event.data);
                                    if (data.event === "staff_reply" || data.event === "staff_joined") {{
                                        try {{
                                            const ctx = new (window.AudioContext || window.webkitAudioContext)();
                                            const osc = ctx.createOscillator();
                                            const gain = ctx.createGain();
                                            osc.connect(gain);
                                            gain.connect(ctx.destination);
                                            osc.frequency.value = 587.33;
                                            gain.gain.setValueAtTime(0.15, ctx.currentTime);
                                            gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.3);
                                            osc.start();
                                            osc.stop(ctx.currentTime + 0.3);
                                        }} catch(e) {{}}
                                    }}
                                }} catch(e) {{}}
                            }};

                            ws.onclose = function() {{
                                if (pWin.__chatWsUrl !== wsUrl) return;
                                if (pWin.__chatWsReconnectTimer) clearTimeout(pWin.__chatWsReconnectTimer);
                                pWin.__chatWsReconnectTimer = setTimeout(connectChatWs, 2500);
                            }};
                        }}

                        connectChatWs();
                    }} catch (e) {{}}
                }})();
            </script>
            """,
            height=0,
            width=0,
        )
    else:
        st.components.v1.html(
            """
            <script>
                (function() {
                    try {
                        const pWin = window.parent || window;
                        pWin.__chatWsUrl = null;
                        if (pWin.__chatWsReconnectTimer) {
                            clearTimeout(pWin.__chatWsReconnectTimer);
                            pWin.__chatWsReconnectTimer = null;
                        }
                        if (pWin.__chatWs) {
                            try { pWin.__chatWs.close(); } catch (e) {}
                            pWin.__chatWs = null;
                        }
                    } catch (e) {}
                })();
            </script>
            """,
            height=0,
            width=0,
        )

    st.divider()

    # 4. GỢI Ý CÂU HỎI NHANH (FAQ CHIPS) - Chỉ hiện khi đang chat với Bot AI
    if not active_ticket or active_ticket.get("status") not in ["WAITING", "IN_PROGRESS"]:
        with st.expander("💡 Gợi Ý Câu Hỏi Thường Gặp & Phím Tắt Nhanh (Nhấn để gửi ngay)", expanded=False):
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                st.button(
                    "📦 Chính sách đổi trả?",
                    key="quick_faq_1",
                    use_container_width=True,
                    on_click=_set_injected_prompt,
                    args=("Chính sách đổi trả hàng tại TechMart quy định như thế nào?",),
                )
            with c2:
                st.button(
                    "🚚 Thời gian & phí ship?",
                    key="quick_faq_2",
                    use_container_width=True,
                    on_click=_set_injected_prompt,
                    args=("Thời gian và chi phí vận chuyển hàng của TechMart ra sao?",),
                )
            with c3:
                st.button(
                    "🛡️ Quy định bảo hành?",
                    key="quick_faq_3",
                    use_container_width=True,
                    on_click=_set_injected_prompt,
                    args=("Quy định bảo hành thiết bị điện tử của TechMart gồm những gì?",),
                )
            with c4:
                st.button(
                    "👨‍💼 Gặp nhân viên",
                    key="quick_faq_4",
                    use_container_width=True,
                    on_click=_set_injected_prompt,
                    args=("Gặp nhân viên",),
                )

    # Đọc trước prompt nếu vừa gửi để ẩn banner trống
    pending_prompt = st.session_state.get("customer_chat_input") or st.session_state.get("injected_prompt")
    # 5. HIỂN THỊ LỊCH SỬ TIN NHẮN (Chỉ polling realtime khi có ticket WAITING / IN_PROGRESS)
    if is_handoff_active:
        render_live_messages(api=api, active_conv_id=active_conv_id)
    else:
        _render_messages_body(
            api=api,
            active_conv_id=active_conv_id,
            messages=messages,
            hide_empty_hint=bool(pending_prompt),
        )

    # 6. NHẬP CÂU HỎI MỚI (st.chat_input)
    prompt = st.chat_input(
        "Nhập tin nhắn hoặc câu hỏi của bạn tại đây (nhấn Enter để gửi)...",
        key="customer_chat_input",
    )

    if not prompt and st.session_state.get("injected_prompt"):
        prompt = st.session_state.pop("injected_prompt")

    if prompt and prompt.strip():
        user_text = prompt.strip()
        with st.chat_message("user"):
            st.markdown(user_text)

        # Kiểm tra xem cuộc hội thoại hiện tại có đang chờ hoặc đang được Nhân viên CSKH phụ trách không
        curr_conv_status = next(
            (c.get("status") for c in conversations if str(c.get("id")) == str(active_conv_id)),
            "ACTIVE",
        )
        is_live_or_waiting_staff = is_handoff_active or curr_conv_status in ["WAITING", "IN_PROGRESS"]

        if is_live_or_waiting_staff:
            try:
                api.send_chat(message=user_text, conversation_id=active_conv_id)
                st.rerun()
            except Exception as exc:
                st.error(f"❌ Không thể gửi tin nhắn: {exc}")
        else:
            # Ngược lại -> Stream phản hồi từ Bot AI bằng st.write_stream
            with st.chat_message("assistant", avatar="🤖"):
                stream_meta: Dict[str, Any] = {}
                try:
                    st.write_stream(
                        api.stream_chat(
                            message=user_text,
                            conversation_id=active_conv_id,
                            result_meta=stream_meta,
                        )
                    )

                    resolved_conv_id = active_conv_id or stream_meta.get("conversation_id")
                    sources = stream_meta.get("sources", [])
                    if resolved_conv_id and sources:
                        st.session_state[f"conv_last_sources_{resolved_conv_id}"] = sources

                    if not active_conv_id and resolved_conv_id:
                        st.session_state["active_conv_id"] = resolved_conv_id
                        st.rerun()

                    if stream_meta.get("is_fallback"):
                        st.warning(
                            "⚠️ Hệ thống chưa tìm thấy thông tin phù hợp trong tài liệu. "
                            "Yêu cầu của bạn đã được chuyển đến nhân viên chăm sóc khách hàng (CSKH)."
                        )
                        st.rerun()

                    if sources:
                        _render_sources_box(sources, expanded=True)

                except Exception as exc:
                    st.error(f"❌ Không thể xử lý câu hỏi: {exc}")
                    st.info("💡 Bạn có thể nhấn nút **'🆘 Gặp nhân viên CSKH'** ở phía trên để được hỗ trợ trực tiếp.")
