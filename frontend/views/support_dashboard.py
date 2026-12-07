"""Support Staff Dashboard Module for Streamlit

Empowers customer support agents to review escalated tickets, inspect full chat contexts,
claim tickets to join customer conversations directly (Shopee style), and end sessions
to automatically return control back to the AI Bot with a 5-minute inactivity timeout.
"""

from datetime import datetime, timezone
import streamlit as st
from services.api_client import APIClient


# Từ điển chuyển đổi trạng thái hiển thị thân thiện
STATUS_MAP = {
    "Chờ tiếp nhận": "WAITING",
    "Đang xử lý": "IN_PROGRESS",
    "Đã giải quyết": "RESOLVED",
    "Tất cả": None,
}

STATUS_LABELS_VI = {
    "WAITING": "Chờ tiếp nhận",
    "IN_PROGRESS": "Đang xử lý",
    "RESOLVED": "Đã giải quyết",
}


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


def _select_ticket(ticket_id: str) -> None:
    """Callback chọn ticket để xử lý (tránh st.rerun() thừa)."""
    st.session_state["selected_ticket_id"] = ticket_id


def _load_more_staff_messages(limit_key: str, step: int = 20) -> None:
    """Callback tải thêm 20 tin nhắn cũ ở khung chat nhân viên."""
    st.session_state[limit_key] = st.session_state.get(limit_key, 20) + step


@st.fragment(run_every=5)
def render_live_support_workspace(api: APIClient):
    """Khu vực làm việc thời gian thực tự động cập nhật mỗi 5 giây."""
    # 1. TỰ ĐỘNG CHUYỂN BỘ LỌC NẾU CÓ YÊU CẦU CHUYỂN TAB (VD: TỪ TIẾP NHẬN -> ĐANG XỬ LÝ)
    if "target_staff_filter" in st.session_state:
        st.session_state["staff_filter_radio"] = st.session_state.pop("target_staff_filter")

    filter_options = ["Chờ tiếp nhận", "Đang xử lý", "Đã giải quyết", "Tất cả"]
    saved_filter = st.session_state.get("staff_filter_radio", "Chờ tiếp nhận")
    curr_idx = filter_options.index(saved_filter) if saved_filter in filter_options else 0

    # BỘ LỌC TRẠNG THÁI YÊU CẦU & NÚT LÀM MỚI (NẰM TRONG FRAGMENT ĐỂ PHẢN ỨNG TỨC THÌ)
    col_filter, col_action = st.columns([3, 1])
    with col_filter:
        status_filter_label = st.radio(
            "Lọc trạng thái:",
            filter_options,
            index=curr_idx,
            key="staff_filter_radio",
            horizontal=True,
        )
    with col_action:
        st.button("🔄 Làm mới", use_container_width=True)

    st.divider()

    api_filter = STATUS_MAP.get(status_filter_label)

    # 2. TẢI DANH SÁCH TICKETS
    try:
        tickets = api.list_tickets(status=api_filter)
    except Exception as exc:
        st.error(f"Lỗi tải danh sách yêu cầu: {exc}")
        tickets = []

    # BỐ CỤC PHÂN VÙNG 2 CỘT RÕ RÀNG: DANH SÁCH YÊU CẦU (30%) VÀ BÀN LÀM VIỆC RỘNG RÃI (70%)
    col_list, col_detail = st.columns([1.0, 2.4], gap="large")

    # ==========================================================================
    # CỘT 1: DANH SÁCH YÊU CẦU (REQUEST LIST)
    # ==========================================================================
    with col_list:
        st.markdown(
            f"""
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                <h4 style="margin: 0; font-size: 15px; font-weight: 700; color: #1e293b;">📋 Danh Sách Yêu Cầu ({len(tickets)})</h4>
                <span style="font-size: 12px; color: #64748b;">Trạng thái: <b>{status_filter_label}</b></span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if not tickets:
            st.info(f"Không có yêu cầu nào ở mục '{status_filter_label}'.")
        else:
            for t in tickets:
                t_id = t["id"]
                subj = t.get("subject", "Yêu cầu hỗ trợ")
                stt = t.get("status")
                cust_name = t.get("customer_name") or "Khách hàng"
                created_at_raw = t.get("created_at", "")
                created_str = created_at_raw[:16].replace("T", " ") if created_at_raw else ""

                icon = "🔴" if stt == "WAITING" else ("🟡" if stt == "IN_PROGRESS" else "🟢")
                is_selected = (st.session_state.get("selected_ticket_id") == t_id)

                label = f"{icon} {subj[:28]}"
                st.button(
                    label,
                    key=f"tick_{t_id}",
                    use_container_width=True,
                    disabled=is_selected,
                    on_click=_select_ticket,
                    args=(t_id,),
                )

                # Chú thích tóm tắt dưới nút
                if is_selected:
                    st.caption(f"👉 **Đang xem:** {cust_name} • `{created_str}`")

    # Xác định ticket được chọn
    selected_ticket_id = st.session_state.get("selected_ticket_id")
    if not selected_ticket_id and tickets:
        selected_ticket_id = tickets[0]["id"]
        st.session_state["selected_ticket_id"] = selected_ticket_id

    # ==========================================================================
    # CỘT 2: BÀN TRÒ CHUYỆN TRỰC TIẾP VỚI KHÁCH HÀNG (LIVE WORKSTATION)
    # ==========================================================================
    with col_detail:
        if not selected_ticket_id:
            st.markdown(
                """
                <div style="background: #f8fafc; border: 2px dashed #cbd5e1; border-radius: 12px; padding: 40px; text-align: center; color: #64748b;">
                    <div style="font-size: 36px; margin-bottom: 10px;">📋</div>
                    <div style="font-weight: 700; font-size: 16px;">Chưa chọn yêu cầu nào</div>
                    <div style="font-size: 13px; margin-top: 4px;">Vui lòng chọn một yêu cầu từ danh sách bên trái để tham gia hỗ trợ trực tiếp.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            return

        curr_ticket = None
        try:
            curr_ticket = api.get_ticket(selected_ticket_id)
        except Exception:
            curr_ticket = next((t for t in tickets if t["id"] == selected_ticket_id), None)

        if not curr_ticket and tickets:
            curr_ticket = tickets[0]
            st.session_state["selected_ticket_id"] = curr_ticket["id"]

        if not curr_ticket:
            st.info("Đang tải dữ liệu chi tiết yêu cầu...")
            return

        curr_stt = curr_ticket.get("status")
        conv_id = curr_ticket.get("conversation_id")

        # Lấy lịch sử tin nhắn
        try:
            messages = api.get_messages(conv_id)
        except Exception:
            messages = []

        # TÍNH TOÁN ĐẾM NGƯỢC 5 PHÚT KHÔNG TƯƠNG TÁC (SHOPEE STYLE)
        remaining_secs, countdown_str = calculate_inactivity_countdown(messages)

        # Tự động đóng phiên nếu quá 5 phút
        if curr_stt == "IN_PROGRESS" and remaining_secs <= 0:
            try:
                api.update_ticket_status(curr_ticket["id"], "RESOLVED")
                st.session_state["target_staff_filter"] = "Đã giải quyết"
                st.toast("⏱️ Đã hết 5 phút không có phản hồi từ khách hàng. Phiên hỗ trợ tự động kết thúc và trả về cho Bot AI.")
                st.rerun()
            except Exception:
                pass

        stt_label_vi = STATUS_LABELS_VI.get(curr_stt, curr_stt)
        stt_badge_color = "#ef4444" if curr_stt == "WAITING" else ("#f59e0b" if curr_stt == "IN_PROGRESS" else "#10b981")

        # 1. THẺ TIÊU ĐỀ CUỘC TRÒ CHUYỆN
        st.markdown(
            f"""
            <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 18px 22px; margin-bottom: 12px; box-shadow: 0 4px 16px -2px rgba(15, 23, 42, 0.04);">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 10px;">
                    <div>
                        <h3 style="margin: 0; font-size: 17px; font-weight: 800; color: #0f172a;">💬 {curr_ticket.get('subject')}</h3>
                        <div style="font-size: 13px; color: #64748b; margin-top: 4px;">
                            Khách hàng: <b>{curr_ticket.get('customer_name', 'Khách hàng')}</b>
                        </div>
                    </div>
                    <span style="background: {stt_badge_color}; color: white; padding: 4px 14px; border-radius: 20px; font-size: 12px; font-weight: 700; box-shadow: 0 2px 6px rgba(0,0,0,0.1);">
                        {stt_label_vi}
                    </span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # 2. THANH THAO TÁC: TIẾP NHẬN HOẶC KẾT THÚC HỖ TRỢ (TRẢ VỀ BOT AI)
        if curr_stt == "WAITING":
            st.warning("⚠️ Yêu cầu này đang ở hàng chờ. Nhấn nút bên dưới để tham gia trực tiếp vào đoạn chat của khách hàng:")
            if st.button("🤝 Tiếp nhận xử lý & Tham gia cuộc hội thoại", type="primary", use_container_width=True):
                try:
                    api.assign_ticket(curr_ticket["id"])
                    st.session_state["target_staff_filter"] = "Đang xử lý"
                    st.session_state["selected_ticket_id"] = curr_ticket["id"]
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Không thể tiếp nhận: {e}")

        elif curr_stt == "IN_PROGRESS":
            col_timer, col_end = st.columns([3, 2])
            with col_timer:
                st.markdown(
                    f"""
                    <div style="background: linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%); border: 1px solid #a7f3d0; border-radius: 10px; padding: 10px 14px; display: flex; align-items: center; gap: 8px;">
                        <span class="pulse-circle"></span>
                        <span style="font-size: 12.5px; color: #065f46; font-weight: 600;">
                            ⏳ Đếm ngược không phản hồi: <b style="color: #b91c1c; font-size: 13px;">{countdown_str}</b>
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with col_end:
                if st.button("🛑 Kết thúc hỗ trợ & Trả về Bot AI", type="secondary", use_container_width=True, help="Đóng phiên hỗ trợ trực tiếp và trả quyền điều khiển về cho Bot AI"):
                    try:
                        api.update_ticket_status(curr_ticket["id"], "RESOLVED")
                        st.session_state["target_staff_filter"] = "Đã giải quyết"
                        st.session_state["selected_ticket_id"] = curr_ticket["id"]
                        st.rerun()
                    except Exception as e:
                        st.error(f"❌ Không thể kết thúc: {e}")

        # 3. LỊCH SỬ ĐOẠN CHAT TRỰC TIẾP (PHÂN TRANG 20 TIN NHẮN GẦN NHẤT)
        st.markdown("<h5 style='margin-top: 14px; margin-bottom: 8px; font-weight: 700; color: #1e293b;'>📜 Nội dung cuộc hội thoại</h5>", unsafe_allow_html=True)
        chat_container = st.container(height=360)
        with chat_container:
            if not messages:
                st.caption("Chưa có tin nhắn trong hội thoại này.")
            else:
                staff_limit_key = f"staff_msg_limit_{conv_id}"
                staff_limit = st.session_state.get(staff_limit_key, 20)
                if len(messages) > staff_limit:
                    remaining = len(messages) - staff_limit
                    st.button(
                        f"⬆️ Xem thêm tin nhắn cũ ({remaining} tin)",
                        key=f"btn_staff_load_more_{conv_id}",
                        on_click=_load_more_staff_messages,
                        args=(staff_limit_key, 20),
                        use_container_width=True,
                    )
                    visible_messages = messages[-staff_limit:]
                else:
                    visible_messages = messages

                for m in visible_messages:
                    sender = m.get("sender_type")
                    txt = m.get("message", "")
                    if sender == "CUSTOMER":
                        with st.chat_message("user"):
                            st.markdown(f"**[Khách hàng]:** {txt}")
                    elif sender == "AI":
                        with st.chat_message("assistant", avatar="🤖"):
                            st.markdown(f"**[Trợ lý AI]:** {txt}")
                    elif sender == "STAFF":
                        with st.chat_message("assistant", avatar="👨‍💼"):
                            st.markdown(f"**[Nhân viên CSKH]:** {txt}")

        # 4. KHUNG SOẠN TIN NHẮN TRỰC TIẾP (CHỈ HIỂN THỊ KHI ĐANG HỖ TRỢ IN_PROGRESS)
        if curr_stt == "IN_PROGRESS":
            st.markdown(
                """
                <div style="margin-top: 12px; margin-bottom: 6px; display: flex; justify-content: space-between; align-items: center;">
                    <span style="font-weight: 700; font-size: 13.5px; color: #047857;">💬 Soạn phản hồi trực tiếp tới Khách hàng:</span>
                    <span style="font-size: 12px; color: #64748b;">(Nhấn <b>Enter</b> hoặc biểu tượng 🚀 để gửi tức thì)</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            staff_msg = st.chat_input(
                "Nhập nội dung tin nhắn tư vấn và hỗ trợ khách hàng tại đây (nhấn Enter để gửi)...",
                key=f"staff_chat_input_{curr_ticket['id']}",
            )
            if staff_msg and staff_msg.strip():
                try:
                    api.reply_ticket(curr_ticket["id"], staff_msg.strip())
                    st.rerun()
                except Exception as exc:
                    st.error(f"❌ Không thể gửi phản hồi: {exc}")
        elif curr_stt == "RESOLVED":
            st.info("✅ Yêu cầu này đã được đánh dấu giải quyết xong và quyền điều khiển cuộc trò chuyện đã được trả về cho Bot AI.")


def render_support_dashboard(api: APIClient, current_user: dict):
    """Bảng điều khiển Nhân viên Chăm sóc Khách hàng (Support Staff Dashboard)."""
    # 1. TIÊU ĐỀ BÀN LÀM VIỆC (CĂN GIỮA)
    st.markdown(
        """
        <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px 24px; margin-bottom: 16px; box-shadow: 0 4px 16px -2px rgba(15, 23, 42, 0.04); text-align: center; display: flex; flex-direction: column; align-items: center; justify-content: center;">
            <h2 style="margin: 0; font-size: 20px; font-weight: 800; color: #0f172a; display: flex; align-items: center; justify-content: center; gap: 8px; text-align: center;">
                <span>👨‍💼</span> Hộp Thư Hỗ Trợ Khách Hàng (Support Center)
            </h2>
            <p style="margin: 6px 0 0 0; font-size: 13.5px; color: #64748b; text-align: center;">Tiếp nhận và tham gia trò chuyện trực tiếp 1-1 với khách hàng theo phong cách Shopee Assistant.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2. WEBSOCKET REALTIME COMPONENT (CHẠY NGẦM, PHÁT CHUÔNG BÁO)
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
                    const wsUrl = proto + '//' + host + ':8000/api/v1/ws/support/tickets?token=' + encodeURIComponent("{ws_token}");
                    const pWin = window.parent || window;
                    if (pWin.__staffWs && pWin.__staffWsUrl === wsUrl && pWin.__staffWs.readyState <= 1) {{
                        return;
                    }}
                    if (pWin.__staffWsReconnectTimer) {{
                        clearTimeout(pWin.__staffWsReconnectTimer);
                        pWin.__staffWsReconnectTimer = null;
                    }}
                    if (pWin.__staffWs) {{
                        try {{ pWin.__staffWs.close(); }} catch(e) {{}}
                    }}
                    pWin.__staffWsUrl = wsUrl;

                    function connectStaffWs() {{
                        if (pWin.__staffWsUrl !== wsUrl) return;
                        if (pWin.__staffWs && pWin.__staffWs.readyState <= 1) return;
                        const ws = new WebSocket(wsUrl);
                        pWin.__staffWs = ws;

                        ws.onmessage = function(event) {{
                            try {{
                                const data = JSON.parse(event.data);
                                if (data.event === "new_ticket") {{
                                    // Âm thanh chuông báo khi có yêu cầu mới
                                    try {{
                                        const ctx = new (window.AudioContext || window.webkitAudioContext)();
                                        const osc = ctx.createOscillator();
                                        const gain = ctx.createGain();
                                        osc.connect(gain);
                                        gain.connect(ctx.destination);
                                        osc.frequency.value = 880;
                                        gain.gain.setValueAtTime(0.2, ctx.currentTime);
                                        gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.4);
                                        osc.start();
                                        osc.stop(ctx.currentTime + 0.4);
                                    }} catch(e) {{}}
                                }}
                            }} catch (e) {{}}
                        }};

                        ws.onclose = function() {{
                            if (pWin.__staffWsUrl !== wsUrl) return;
                            if (pWin.__staffWsReconnectTimer) clearTimeout(pWin.__staffWsReconnectTimer);
                            pWin.__staffWsReconnectTimer = setTimeout(connectStaffWs, 2500);
                        }};
                    }}

                    connectStaffWs();
                }} catch(e) {{}}
            }})();
        </script>
        """,
        height=0,
        width=0,
    )

    # 3. KHU VỰC LÀM VIỆC TỰ ĐỘNG CẬP NHẬT REALTIME (FRAGMENT)
    render_live_support_workspace(api=api)
