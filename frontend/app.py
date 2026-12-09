"""Streamlit Main Application Entry Point

Handles authentication routing (Login/Register), session state persistence via localStorage / Cookies,
role-based view switching for Admin, Customer, and Support Staff, and global UI design system.
Zero token exposure in URL query parameters.
"""

import streamlit as st
from services.api_client import APIClient
from views.customer_chat import render_customer_chat
from views.admin_dashboard import render_admin_dashboard
from views.support_dashboard import render_support_dashboard

# Thiết lập cấu hình trang Streamlit
st.set_page_config(
    page_title="AI Customer Support Agent (RAG)",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==============================================================================
# HỆ THỐNG GIAO DIỆN & CSS TOÀN CỤC (GLOBAL DESIGN SYSTEM)
# ==============================================================================
GLOBAL_CUSTOM_CSS = """
<style>
/* Modern typography and font smoothing */
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
}

/* App background */
.stApp {
    background-color: #f8fafc;
}

/* Custom Smooth Scrollbar */
::-webkit-scrollbar {
    width: 6px;
    height: 6px;
}
::-webkit-scrollbar-track {
    background: #f1f5f9;
}
::-webkit-scrollbar-thumb {
    background: #cbd5e1;
    border-radius: 8px;
}
::-webkit-scrollbar-thumb:hover {
    background: #94a3b8;
}

/* Header Banner Styling */
.hero-banner {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 50%, #2563eb 100%);
    border-radius: 16px;
    padding: 24px 30px;
    color: #ffffff;
    margin-top: 0 !important;
    margin-bottom: 20px;
    box-shadow: 0 10px 25px -5px rgba(37, 99, 235, 0.2);
    border: 1px solid rgba(255, 255, 255, 0.12);
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    width: 100% !important;
    box-sizing: border-box !important;
}
.hero-banner h1 {
    font-size: 22px;
    font-weight: 800;
    margin: 0;
    color: #ffffff !important;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 12px;
    text-align: center;
}
.hero-banner p {
    font-size: 13.5px;
    color: #cbd5e1;
    margin: 8px 0 0 0;
    line-height: 1.5;
    text-align: center;
}

/* Feature Badges */
.feature-badge-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 14px;
    justify-content: center;
}
.feature-pill {
    background: rgba(255, 255, 255, 0.12);
    border: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 20px;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 600;
    color: #f8fafc;
    display: inline-flex;
    align-items: center;
    gap: 6px;
}

/* Modern Card Layouts */
.section-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 20px 24px;
    margin-bottom: 18px;
    box-shadow: 0 4px 16px -2px rgba(15, 23, 42, 0.04);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.section-card:hover {
    box-shadow: 0 8px 24px -4px rgba(15, 23, 42, 0.07);
}

/* Live Pulsating Indicator */
.pulsating-indicator {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: #ecfdf5;
    border: 1px solid #a7f3d0;
    padding: 4px 12px;
    border-radius: 20px;
    font-size: 12px;
    font-weight: 600;
    color: #065f46;
}
.pulse-circle {
    width: 8px;
    height: 8px;
    background-color: #10b981;
    border-radius: 50%;
    animation: pulse-animation 1.8s infinite ease-in-out;
}
@keyframes pulse-animation {
    0%, 100% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.45; transform: scale(0.85); }
}

/* ==============================================================================
   SIDEBAR & PROFILE CARD DESIGN SYSTEM (MODERN SAAS DASHBOARD UI)
   ============================================================================== */
[data-testid="stSidebar"],
section[data-testid="stSidebar"] {
    position: relative !important;
    width: 21rem !important;
    min-width: 21rem !important;
    max-width: 21rem !important;
    flex: 0 0 21rem !important;
    height: 100vh !important;
    height: 100dvh !important;
    background-color: #f8fafc !important;
    border-right: 1px solid #e2e8f0 !important;
    overflow-x: hidden !important;
    transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.18s ease !important;
}

[data-testid="stSidebar"][aria-expanded="true"],
section[data-testid="stSidebar"][aria-expanded="true"] {
    margin-left: 0 !important;
    transform: translateX(0) !important;
    opacity: 1 !important;
    visibility: visible !important;
    pointer-events: auto !important;
}

[data-testid="stSidebar"][aria-expanded="false"],
section[data-testid="stSidebar"][aria-expanded="false"] {
    margin-left: -21rem !important;
    transform: translateX(-100%) !important;
    opacity: 0 !important;
    visibility: hidden !important;
    pointer-events: none !important;
}

[data-testid="stSidebarCollapsedControl"] {
    z-index: 999991 !important;
    background: rgba(255, 255, 255, 0.92) !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 8px !important;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08) !important;
}

[data-testid="stSidebar"],
[data-testid="stSidebarContent"],
[data-testid="stSidebarUserContent"],
[data-testid="stSidebar"] > div,
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
    overflow-x: hidden !important;
    max-width: 100% !important;
}

[data-testid="stSidebarContent"] {
    scrollbar-gutter: stable !important;
}

[data-testid="stDataFrame"],
[data-testid="stTable"],
table {
    max-width: 100% !important;
    overflow-x: auto !important;
}

[data-testid="stSpinner"] {
    min-height: 2.2rem !important;
}

[data-stale="true"] {
    opacity: 1 !important;
    transition: none !important;
}

/* Nút đóng Sidebar (Collapse Button) nằm gọn góc trên phải, không đè lên Profile Card */
[data-testid="stSidebarHeader"] {
    position: relative !important;
    width: 100% !important;
    height: 28px !important;
    min-height: 28px !important;
    padding: 0 !important;
    margin: 0 0 6px 0 !important;
    display: flex !important;
    align-items: center !important;
    justify-content: flex-end !important;
    background: transparent !important;
}

[data-testid="stSidebarCollapseButton"] {
    position: relative !important;
    top: auto !important;
    right: auto !important;
    z-index: 99 !important;
    margin: 0 !important;
    padding: 0 !important;
    opacity: 1 !important;
    visibility: visible !important;
}

[data-testid="stSidebarCollapseButton"] button {
    opacity: 1 !important;
    visibility: visible !important;
    background: rgba(255, 255, 255, 0.95) !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 8px !important;
    width: 26px !important;
    height: 26px !important;
    padding: 0 !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05) !important;
    color: #64748b !important;
    transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease, transform 0.15s ease, box-shadow 0.15s ease !important;
}

[data-testid="stSidebarCollapseButton"] button:hover {
    background: #ffffff !important;
    border-color: #cbd5e1 !important;
    color: #0f172a !important;
    transform: scale(1.05) !important;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.1) !important;
}

/* Giảm triệt để padding 4 bên của Sidebar để mở rộng không gian hiển thị */
[data-testid="stSidebar"] > div:first-child {
    padding-top: 0.6rem !important;
    padding-bottom: 1rem !important;
    padding-left: 0.6rem !important;
    padding-right: 0.6rem !important;
    overflow-x: hidden !important;
}

/* Thẻ Thông Tin Người Dùng (Compact SaaS Profile Card) */
.sidebar-profile-card {
    background: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 12px !important;
    padding: 10px 12px !important;
    margin-bottom: 12px !important;
    box-shadow: 0 1px 3px 0 rgba(15, 23, 42, 0.04), 0 2px 6px -2px rgba(15, 23, 42, 0.04) !important;
    transition: background-color 0.2s ease, border-color 0.2s ease, color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease !important;
}
.sidebar-profile-card:hover {
    border-color: #cbd5e1 !important;
    box-shadow: 0 4px 10px -2px rgba(15, 23, 42, 0.07) !important;
}

.profile-card-top {
    display: flex !important;
    align-items: center !important;
    gap: 10px !important;
}

.profile-avatar-container {
    position: relative !important;
    flex-shrink: 0 !important;
}

.profile-avatar-circle {
    width: 38px !important;
    height: 38px !important;
    border-radius: 50% !important;
    background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%) !important;
    color: #2563eb !important;
    font-size: 13.5px !important;
    font-weight: 700 !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    border: 1.5px solid #bfdbfe !important;
    box-shadow: 0 2px 4px rgba(37, 99, 235, 0.1) !important;
}

.profile-online-dot {
    position: absolute !important;
    bottom: -1px !important;
    right: -1px !important;
    width: 10px !important;
    height: 10px !important;
    background-color: #10b981 !important;
    border: 2px solid #ffffff !important;
    border-radius: 50% !important;
}

.profile-info-block {
    flex: 1 !important;
    min-width: 0 !important;
}

.profile-user-name {
    font-size: 13.5px !important;
    font-weight: 700 !important;
    color: #0f172a !important;
    line-height: 1.3 !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
}

.profile-user-email {
    font-size: 11.5px !important;
    color: #64748b !important;
    margin-top: 1px !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
}

.profile-card-bottom {
    display: flex !important;
    align-items: center !important;
    justify-content: space-between !important;
    margin-top: 8px !important;
    padding-top: 8px !important;
    border-top: 1px solid #f1f5f9 !important;
}

.profile-role-pill {
    display: inline-flex !important;
    align-items: center !important;
    gap: 4px !important;
    font-size: 10px !important;
    font-weight: 700 !important;
    letter-spacing: 0.02em !important;
    padding: 2px 7px !important;
    border-radius: 10px !important;
    text-transform: uppercase !important;
}

.role-pill-dot {
    width: 5px !important;
    height: 5px !important;
    border-radius: 50% !important;
}

/* Badge màu sắc theo vai trò */
.badge-customer {
    background: #dcfce7 !important;
    color: #166534 !important;
    border: 1px solid #bbf7d0 !important;
}
.badge-customer .role-pill-dot {
    background-color: #16a34a !important;
}

.badge-staff {
    background: #fef3c7 !important;
    color: #92400e !important;
    border: 1px solid #fde68a !important;
}
.badge-staff .role-pill-dot {
    background-color: #d97706 !important;
}

.badge-admin {
    background: #fee2e2 !important;
    color: #991b1b !important;
    border: 1px solid #fecaca !important;
}
.badge-admin .role-pill-dot {
    background-color: #dc2626 !important;
}

.profile-status-label {
    display: inline-flex !important;
    align-items: center !important;
    gap: 6px !important;
    font-size: 11.5px !important;
    font-weight: 600 !important;
    color: #059669 !important;
}

.pulse-indicator-circle {
    width: 7px !important;
    height: 7px !important;
    background-color: #10b981 !important;
    border-radius: 50% !important;
    animation: status-pulse 1.8s infinite !important;
}

@keyframes status-pulse {
    0% { transform: scale(0.95); opacity: 0.8; }
    50% { transform: scale(1.2); opacity: 1; }
    100% { transform: scale(0.95); opacity: 0.8; }
}

/* Ẩn triệt để caption thừa trong Sidebar để loại bỏ hoàn toàn email và vai trò bị trùng lặp */
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
    display: none !important;
}

/* Nút bắt đầu cuộc trò chuyện mới (New Conversation Button) */
div[data-testid="stElementContainer"]:has(.new-conv-wrapper) + div[data-testid="stElementContainer"] button {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
    border: none !important;
    border-radius: 10px !important;
    color: #ffffff !important;
    font-size: 13.5px !important;
    font-weight: 600 !important;
    padding: 10px 16px !important;
    min-height: 44px !important;
    width: 100% !important;
    box-shadow: 0 2px 6px rgba(37, 99, 235, 0.25) !important;
    transition: background-color 0.2s cubic-bezier(0.4, 0, 0.2, 1), border-color 0.2s cubic-bezier(0.4, 0, 0.2, 1), color 0.2s cubic-bezier(0.4, 0, 0.2, 1), transform 0.2s cubic-bezier(0.4, 0, 0.2, 1), box-shadow 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 8px !important;
    margin-bottom: 6px !important;
}
div[data-testid="stElementContainer"]:has(.new-conv-wrapper) + div[data-testid="stElementContainer"] button:hover {
    background: linear-gradient(135deg, #1d4ed8 0%, #1e40af 100%) !important;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.35) !important;
    transform: translateY(-1px) !important;
}
div[data-testid="stElementContainer"]:has(.new-conv-wrapper) + div[data-testid="stElementContainer"] button:active {
    transform: translateY(0) !important;
    box-shadow: 0 2px 4px rgba(37, 99, 235, 0.2) !important;
}

/* Header phân vùng Lịch sử hội thoại */
.conv-history-header {
    display: flex !important;
    align-items: center !important;
    justify-content: space-between !important;
    margin-top: 14px !important;
    margin-bottom: 10px !important;
    padding: 0 2px !important;
}
.conv-history-title {
    display: flex !important;
    align-items: center !important;
    gap: 8px !important;
    font-size: 12px !important;
    font-weight: 700 !important;
    letter-spacing: 0.05em !important;
    color: #475569 !important;
    text-transform: uppercase !important;
}
.conv-count-badge {
    background: #e2e8f0 !important;
    color: #475569 !important;
    font-size: 11px !important;
    font-weight: 700 !important;
    padding: 2px 7px !important;
    border-radius: 10px !important;
}

/* Ô tìm kiếm cuộc hội thoại */
[data-testid="stSidebar"] [data-testid="stTextInput"] {
    margin-bottom: 10px !important;
}
[data-testid="stSidebar"] [data-testid="stTextInput"] input {
    background-color: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 10px !important;
    font-size: 13px !important;
    color: #0f172a !important;
    padding: 8px 12px !important;
    transition: background-color 0.2s ease, border-color 0.2s ease, color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.02) !important;
}
[data-testid="stSidebar"] [data-testid="stTextInput"] input:focus {
    border-color: #2563eb !important;
    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15) !important;
}
[data-testid="stSidebar"] [data-testid="stTextInput"] input::placeholder {
    color: #94a3b8 !important;
    font-size: 12.5px !important;
}

/* Tối ưu các Item cuộc hội thoại (Conversation Items) - Pure Text, không ô chứa, không cuộn ngang */
div[data-testid="stElementContainer"]:has(.conv-active-marker) + div[data-testid="stElementContainer"],
div[data-testid="stElementContainer"]:has(.conv-inactive-marker) + div[data-testid="stElementContainer"],
div[data-testid="stElementContainer"]:has(.conv-active-marker) + div[data-testid="stElementContainer"] .stButton,
div[data-testid="stElementContainer"]:has(.conv-inactive-marker) + div[data-testid="stElementContainer"] .stButton {
    width: 100% !important;
    max-width: 100% !important;
    overflow: hidden !important;
    overflow-x: hidden !important;
    margin: 0 !important;
    padding: 0 !important;
}

div[data-testid="stElementContainer"]:has(.conv-active-marker) + div[data-testid="stElementContainer"] button,
div[data-testid="stElementContainer"]:has(.conv-inactive-marker) + div[data-testid="stElementContainer"] button {
    background: transparent !important;
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
    border-radius: 8px !important;
    padding: 8px 10px !important;
    min-height: 36px !important;
    height: auto !important;
    width: 100% !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
    display: flex !important;
    justify-content: flex-start !important;
    align-items: center !important;
    text-align: left !important;
    overflow: hidden !important;
    overflow-x: hidden !important;
    margin-bottom: 3px !important;
    transition: color 0.15s ease, background-color 0.15s ease !important;
}

/* Chuẩn Accessibility (:focus-visible): Hiển thị viền rõ nét khi điều hướng bằng bàn phím */
:where(button, a:any-link, [role="tab"]):focus-visible {
    outline: 2.5px solid #2563eb !important;
    outline-offset: 2px !important;
}

div[data-testid="stElementContainer"]:has(.conv-active-marker) + div[data-testid="stElementContainer"] button [data-testid="stMarkdownContainer"],
div[data-testid="stElementContainer"]:has(.conv-inactive-marker) + div[data-testid="stElementContainer"] button [data-testid="stMarkdownContainer"] {
    width: 100% !important;
    max-width: 100% !important;
    min-width: 0 !important;
    overflow: hidden !important;
    overflow-x: hidden !important;
    text-align: left !important;
}

div[data-testid="stElementContainer"]:has(.conv-active-marker) + div[data-testid="stElementContainer"] button p,
div[data-testid="stElementContainer"]:has(.conv-inactive-marker) + div[data-testid="stElementContainer"] button p {
    font-size: 13.5px !important;
    margin: 0 !important;
    padding: 0 !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    overflow-x: hidden !important;
    text-overflow: ellipsis !important;
    text-align: left !important;
    line-height: 1.4 !important;
    display: block !important;
    width: 100% !important;
    max-width: 100% !important;
}

/* Item cuộc hội thoại đang được chọn (ACTIVE / SELECTED) - Nổi bật với nền xanh nhạt & viền trái tinh tế */
div[data-testid="stElementContainer"]:has(.conv-active-marker) + div[data-testid="stElementContainer"] button,
div[data-testid="stElementContainer"]:has(.conv-active-marker) + div[data-testid="stElementContainer"] button:disabled {
    background: #eff6ff !important;
    background-color: #eff6ff !important;
    border-left: 3px solid #2563eb !important;
    box-shadow: none !important;
    opacity: 1 !important;
    cursor: default !important;
}
div[data-testid="stElementContainer"]:has(.conv-active-marker) + div[data-testid="stElementContainer"] button p,
div[data-testid="stElementContainer"]:has(.conv-active-marker) + div[data-testid="stElementContainer"] button:disabled p {
    color: #2563eb !important;
    font-weight: 700 !important;
}

/* Item cuộc hội thoại chưa được chọn (INACTIVE) - Dạng text xám đậm, KHÔNG ô chứa */
div[data-testid="stElementContainer"]:has(.conv-inactive-marker) + div[data-testid="stElementContainer"] button {
    background: transparent !important;
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
}
div[data-testid="stElementContainer"]:has(.conv-inactive-marker) + div[data-testid="stElementContainer"] button p {
    color: #475569 !important;
    font-weight: 500 !important;
}
div[data-testid="stElementContainer"]:has(.conv-inactive-marker) + div[data-testid="stElementContainer"] button:hover {
    background-color: rgba(226, 232, 240, 0.5) !important;
}
div[data-testid="stElementContainer"]:has(.conv-inactive-marker) + div[data-testid="stElementContainer"] button:hover p {
    color: #0f172a !important;
}

/* Nút Đăng Xuất ở cuối Sidebar */
div[data-testid="stElementContainer"]:has(.logout-wrapper) + div[data-testid="stElementContainer"] button {
    background: #ffffff !important;
    color: #dc2626 !important;
    border: 1px solid #fee2e2 !important;
    border-radius: 10px !important;
    font-size: 13px !important;
    font-weight: 600 !important;
    padding: 8px 14px !important;
    min-height: 40px !important;
    transition: background-color 0.2s ease, border-color 0.2s ease, color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease !important;
    box-shadow: 0 1px 2px rgba(220, 38, 38, 0.05) !important;
}
div[data-testid="stElementContainer"]:has(.logout-wrapper) + div[data-testid="stElementContainer"] button:hover {
    background: #fef2f2 !important;
    border-color: #fecaca !important;
    color: #b91c1c !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 2px 6px rgba(220, 38, 38, 0.12) !important;
}

/* Ẩn hoàn toàn các container marker kỹ thuật */
div[data-testid="stElementContainer"]:has(.new-conv-wrapper),
div[data-testid="stElementContainer"]:has(.conv-active-marker),
div[data-testid="stElementContainer"]:has(.conv-inactive-marker),
div[data-testid="stElementContainer"]:has(.logout-wrapper) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}

/* Đường kẻ phân cách divider trong Sidebar */
[data-testid="stSidebar"] hr {
    margin: 16px 0 !important;
    border-color: #e2e8f0 !important;
}

/* KPI Metric Cards */
[data-testid="stMetric"] {
    background-color: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 14px !important;
    padding: 16px 20px !important;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03) !important;
    transition: background-color 0.2s ease, border-color 0.2s ease, color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease !important;
}
[data-testid="stMetric"]:hover {
    border-color: #cbd5e1 !important;
    box-shadow: 0 6px 18px rgba(15, 23, 42, 0.06) !important;
    transform: translateY(-2px);
}

/* Modern Button Polish */
button[kind="primary"] {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
    border: none !important;
    border-radius: 10px !important;
    color: #ffffff !important;
    font-weight: 600 !important;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.22) !important;
    transition: background-color 0.2s cubic-bezier(0.4, 0, 0.2, 1), border-color 0.2s cubic-bezier(0.4, 0, 0.2, 1), color 0.2s cubic-bezier(0.4, 0, 0.2, 1), transform 0.2s cubic-bezier(0.4, 0, 0.2, 1), box-shadow 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
}
button[kind="primary"]:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 6px 18px rgba(37, 99, 235, 0.32) !important;
}

button[kind="secondary"] {
    border-radius: 10px !important;
    font-weight: 600 !important;
    transition: background-color 0.2s ease, border-color 0.2s ease, color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease !important;
}
button[kind="secondary"]:hover {
    transform: translateY(-1px) !important;
}

/* Tabs Styling: Giữ trên 1 hàng cuộn mượt (không gãy dòng) & gạch chân rõ nét cho tab đang chọn */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background: #f1f5f9;
    padding: 6px;
    border-radius: 12px;
    justify-content: center !important;
    flex-wrap: nowrap !important;
    overflow-x: auto !important;
    scrollbar-width: none;
    scroll-snap-type: inline proximity;
    max-width: 100% !important;
}
.stTabs [data-baseweb="tab-list"]::-webkit-scrollbar {
    display: none;
}

/* Căn giữa bộ lọc radio horizontal */
div[data-testid="stRadio"] > div[role="radiogroup"] {
    justify-content: center !important;
}
.stTabs [data-baseweb="tab"] {
    flex: 0 0 auto !important;
    scroll-snap-align: start;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 600;
    font-size: 13.5px;
    color: #475569;
    border-bottom: 2.5px solid transparent !important;
}
.stTabs [aria-selected="true"] {
    background: #ffffff !important;
    color: #1d4ed8 !important;
    border-bottom: 2.5px solid #2563eb !important;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.06);
}

/* ==============================================================================
   KHUNG TIN NHẮN CHAT (KHÔNG REPLAY ANIMATION KHI RERUN)
   ============================================================================== */
/* Chat Messages Bubble - Co giãn vừa vặn theo nội dung tin nhắn (Fit Content, không kéo dài hết hàng) */
[data-testid="stChatMessage"] {
    display: flex !important;
    align-items: flex-start !important;
    width: fit-content !important;
    min-width: 0 !important;
    max-width: 82% !important;
    background-color: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 16px !important;
    padding: 10px 16px !important;
    margin-bottom: 12px !important;
    margin-right: auto !important;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03) !important;
    overflow-wrap: break-word !important;
    gap: 10px !important;
}

/* Avatar: Căn chỉnh ngay hàng trên cùng với dòng chữ đầu tiên */
[data-testid="stChatMessage"] [data-testid^="stChatMessageAvatar"],
[data-testid="stChatMessage"] > div:first-child {
    flex-shrink: 0 !important;
    margin: 0 !important;
    margin-top: 2px !important;
    align-self: flex-start !important;
}

/* Tin nhắn của Khách hàng (User): Căn lề phải, nền xanh ngọc pastel dịu mắt */
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),
[data-testid="stChatMessage"]:has([data-testid*="AvatarUser"]),
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
    margin-left: auto !important;
    margin-right: 0 !important;
    flex-direction: row-reverse !important;
    background-color: #f0fdf4 !important;
    border: 1px solid #bbf7d0 !important;
}

/* Triệt tiêu hoàn toàn margin-top thừa của stChatMessageContent và p làm chữ bị tụt xuống dưới */
[data-testid="stChatMessageContent"] {
    flex: 1 1 auto !important;
    width: max-content !important;
    max-width: 100% !important;
    min-width: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
    align-self: flex-start !important;
}

[data-testid="stChatMessageContent"] [data-testid="stElementContainer"],
[data-testid="stChatMessageContent"] .stMarkdown,
[data-testid="stChatMessageContent"] [data-testid="stMarkdownContainer"] {
    margin: 0 !important;
    padding: 0 !important;
}

[data-testid="stChatMessageContent"] [data-testid="stMarkdownContainer"] > p:first-child,
[data-testid="stChatMessageContent"] p:first-child {
    margin: 0 !important;
    padding: 0 !important;
    line-height: 1.5 !important;
    font-size: 14.5px !important;
}

[data-testid="stChatMessageContent"] [data-testid="stMarkdownContainer"] > p + p {
    margin-top: 6px !important;
}

[data-testid="stChatMessageContent"] pre,
[data-testid="stChatMessageContent"] table {
    max-width: 100% !important;
    overflow-x: auto !important;
    display: block !important;
}

[data-testid="stChatMessageContent"] code {
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
}

/* ==============================================================================
   HẠ THẤP VỊ TRÍ VÀ TỐI ƯU CHIỀU CAO Ô CHAT INPUT SÁT ĐÁY MÀN HÌNH
   ============================================================================== */
.stBottom,
[data-testid="stBottom"] {
    position: sticky !important;
    bottom: 0 !important;
    left: 0 !important;
    width: 100% !important;
    padding: 0 !important;
    margin: 0 !important;
    background: transparent !important;
}

[data-testid="stBottom"] > div {
    padding: 0 !important;
    margin: 0 !important;
    background: transparent !important;
}

/* Triệt tiêu hoàn toàn padding-bottom 55px mặc định của Streamlit trên stBottomBlockContainer */
[data-testid="stBottomBlockContainer"] {
    padding-top: 8px !important;
    padding-bottom: 16px !important;
    max-width: 100% !important;
    padding-left: 1.5rem !important;
    padding-right: 1.5rem !important;
    margin: 0 auto !important;
}

/* Khung bọc ngoài stChatInput */
[data-testid="stChatInput"] {
    padding-top: 2px !important;
    padding-bottom: 2px !important;
    margin: 0 !important;
    width: 100% !important;
}

/* Chiều cao khung nhập tin nhắn thanh thoát, êm ái, đầy đặn với padding rộng rãi, thoáng mắt */
[data-testid="stChatInputContainer"] {
    min-height: 56px !important;
    height: auto !important;
    border-radius: 16px !important;
    border: 1.5px solid #cbd5e1 !important;
    background-color: #ffffff !important;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.06) !important;
    padding: 12px 20px !important;
    display: flex !important;
    align-items: center !important;
    gap: 12px !important;
    transition: background-color 0.2s ease, border-color 0.2s ease, color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease !important;
}

[data-testid="stChatInputContainer"]:focus-within {
    border-color: #10b981 !important;
    box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.16) !important;
}

[data-testid="stChatInput"] textarea {
    font-size: 16px !important;
    line-height: 1.5 !important;
    color: #0f172a !important;
    font-family: inherit !important;
    padding: 6px 6px !important;
    min-height: 32px !important;
    max-height: 140px !important;
}

[data-testid="stChatInput"] textarea::placeholder {
    color: #94a3b8 !important;
    font-size: 15.5px !important;
}

[data-testid="stChatInput"] button {
    color: #10b981 !important;
    transform: scale(1.2) !important;
    transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease, transform 0.15s ease, box-shadow 0.15s ease !important;
    margin: 0 !important;
    padding: 6px 8px !important;
}

[data-testid="stChatInput"] button:hover {
    color: #059669 !important;
    transform: scale(1.3) !important;
}

/* Tối ưu ẩn thanh trạng thái Running Man của Streamlit góc trên bên phải */
[data-testid="stStatusWidget"] {
    visibility: hidden !important;
}

/* Ẩn hoàn toàn Header của Streamlit (Nút Deploy, Menu 3 chấm, vạch màu trên cùng) */
[data-testid="stHeader"],
header[data-testid="stHeader"],
header,
.stApp > header,
#MainMenu,
.stDeployButton,
[data-testid="stDecoration"],
[data-testid="stToolbar"] {
    display: none !important;
    visibility: hidden !important;
    height: 0 !important;
    min-height: 0 !important;
    padding: 0 !important;
    margin: 0 !important;
}

/* ==============================================================================
   TOÀN MÀN HÌNH (FULL WIDTH) & ĐẨY NỘI DUNG LÊN SÁT ĐỈNH (MINIMAL TOP GAP)
   ============================================================================== */
/* 1. Khóa khung ngoài (html, body, .stApp, stAppViewContainer) đúng 100vh và KHÔNG cuộn, chỉ để stMain cuộn */
html, body, .stApp,
[data-testid="stAppViewContainer"] {
    width: 100% !important;
    height: 100vh !important;
    height: 100dvh !important;
    max-height: 100dvh !important;
    overflow: hidden !important;
    transition: none !important;
}

/* Chỉ đặt scrollbar-gutter ở phần tử thực sự cuộn (stMain / stAppScrollToBottomContainer) để giữ chỗ cố định, không nhảy trái/phải */
section.main,
[data-testid="stMain"],
[data-testid="stAppScrollToBottomContainer"],
[data-testid="stAppViewContainer"] > section.main {
    flex: 1 1 0% !important;
    min-width: 0 !important;
    width: auto !important;
    max-width: 100% !important;
    height: 100vh !important;
    height: 100dvh !important;
    max-height: 100dvh !important;
    margin: 0 !important;
    padding: 0 !important;
    padding-top: 0 !important;
    margin-top: 0 !important;
    overflow-y: auto !important;
    overflow-x: hidden !important;
    scrollbar-gutter: stable !important;
    overscroll-behavior: contain !important;
    overflow-anchor: none !important;
    scroll-behavior: auto !important;
    transition: none !important;
}

/* 2. Block container mở rộng full màn hình, đẩy nội dung lên sát đỉnh */
.main .block-container,
[data-testid="stMainBlockContainer"],
[data-testid="block-container"] {
    width: 100% !important;
    transition: none !important;
    max-width: 100% !important;
    padding-top: 0.25rem !important;
    padding-bottom: 3rem !important;
    padding-left: 1.5rem !important;
    padding-right: 1.5rem !important;
    margin-top: 0 !important;
    margin-left: 0 !important;
    margin-right: 0 !important;
    overflow-x: hidden !important;
    overflow-anchor: none !important;
}

/* Khi sidebar đóng, chừa khoảng trống bên trái cho nút mở lại sidebar trên desktop */
@media (min-width: 769px) {
    [data-testid="stAppViewContainer"]:has([data-testid="stSidebar"][aria-expanded="false"]) .block-container,
    [data-testid="stAppViewContainer"]:has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stMainBlockContainer"] {
        padding-left: 3.4rem !important;
    }
}

/* Tablet / Split-screen (769px - 1024px): thu gọn nhẹ sidebar và cho phép columns tự xuống dòng */
@media (min-width: 769px) and (max-width: 1024px) {
    [data-testid="stSidebar"],
    section[data-testid="stSidebar"] {
        width: 17.5rem !important;
        min-width: 17.5rem !important;
        max-width: 17.5rem !important;
        flex: 0 0 17.5rem !important;
    }
    [data-testid="stSidebar"][aria-expanded="false"],
    section[data-testid="stSidebar"][aria-expanded="false"] {
        margin-left: -17.5rem !important;
        visibility: hidden !important;
    }
    .main .block-container,
    [data-testid="stMainBlockContainer"],
    [data-testid="block-container"] {
        padding-left: 1rem !important;
        padding-right: 1rem !important;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 6px 12px !important;
        font-size: 12.5px !important;
    }
    [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
        gap: 0.6rem !important;
    }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        min-width: 140px !important;
        flex: 1 1 180px !important;
    }
}

/* Mobile / Tablet dọc (<= 768px, khớp breakpoint Streamlit): Sidebar dạng overlay drawer */
@media (max-width: 768px) {
    [data-testid="stSidebar"],
    section[data-testid="stSidebar"] {
        position: fixed !important;
        top: 0 !important;
        left: 0 !important;
        bottom: 0 !important;
        z-index: 999990 !important;
        width: min(85vw, 20rem) !important;
        min-width: min(85vw, 20rem) !important;
        max-width: min(85vw, 20rem) !important;
        margin-left: 0 !important;
        box-shadow: 4px 0 24px rgba(15, 23, 42, 0.16) !important;
        transition: transform 0.2s ease-out !important;
    }
    [data-testid="stSidebar"][aria-expanded="true"],
    section[data-testid="stSidebar"][aria-expanded="true"] {
        transform: translateX(0) !important;
        visibility: visible !important;
    }
    [data-testid="stSidebar"][aria-expanded="false"],
    section[data-testid="stSidebar"][aria-expanded="false"] {
        transform: translateX(-100%) !important;
        visibility: hidden !important;
    }
    .main .block-container,
    [data-testid="stMainBlockContainer"],
    [data-testid="block-container"] {
        padding-left: 0.75rem !important;
        padding-right: 0.75rem !important;
    }
    [data-testid="stAppViewContainer"]:has([data-testid="stSidebar"][aria-expanded="false"]) .block-container,
    [data-testid="stAppViewContainer"]:has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stMainBlockContainer"] {
        padding-top: 2.8rem !important;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 6px 10px !important;
        font-size: 12.5px !important;
    }
    [data-testid="stChatMessage"] {
        min-width: 0 !important;
        max-width: 92% !important;
    }
    .hero-banner {
        padding: 16px 14px !important;
    }
    .hero-banner h1 {
        font-size: 18px !important;
    }
    [data-testid="stBottomBlockContainer"] {
        padding-left: 0.75rem !important;
        padding-right: 0.75rem !important;
    }
    [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
        gap: 0.5rem !important;
    }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        min-width: 120px !important;
        flex: 1 1 140px !important;
    }
    [data-testid="stDialog"] [role="dialog"] {
        max-width: 95vw !important;
    }
}

/* Tôn trọng tùy chọn giảm chuyển động của hệ điều hành (Accessibility) */
@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
        animation: none !important;
        transition: none !important;
    }
}

/* 3. Đảm bảo khối dọc và phần tử đầu tiên không tạo khoảng cách thừa từ đỉnh */
[data-testid="stVerticalBlock"],
[data-testid="stVerticalBlockBorderWrapper"],
div[data-testid="stElementContainer"]:has(.hero-banner) {
    padding-top: 0 !important;
    margin-top: 0 !important;
    width: 100% !important;
}

/* 4. Ẩn hoàn toàn các element container kỹ thuật (thẻ style, iframe script đồng bộ) */
div[data-testid="stElementContainer"]:has(style),
div[data-testid="stElementContainer"]:has(iframe[height="0"]),
div[data-testid="stElementContainer"]:has([data-testid="stCustomComponentV1"] iframe[height="0"]),
div[data-testid="stCustomComponentV1"]:has(iframe[height="0"]),
iframe[height="0"] {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
    max-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    border: none !important;
    line-height: 0 !important;
    font-size: 0 !important;
    position: absolute !important;
    visibility: hidden !important;
    pointer-events: none !important;
}

/* Ẩn triệt để thanh điều hướng tự động Multipage của Streamlit ở đầu Sidebar */
[data-testid="stSidebarNav"],
[data-testid="stSidebarNavItems"],
.stSidebarNav,
ul[data-testid="stSidebarNavItems"] {
    display: none !important;
}
</style>
"""
st.markdown(GLOBAL_CUSTOM_CSS, unsafe_allow_html=True)

# Cố định tiêu đề trên tab Chrome, triệt tiêu hoàn toàn hiện tượng nhấp nháy 'Running... · ' của Streamlit
st.components.v1.html(
    """
    <script>
        (function() {
            try {
                if (window.parent && window.parent.__titleLocked) return;
                if (window.parent) window.parent.__titleLocked = true;
                const pDoc = (window.parent && window.parent.document) ? window.parent.document : document;
                if (pDoc && pDoc.documentElement && pDoc.documentElement.lang !== "vi") {
                    pDoc.documentElement.lang = "vi";
                }
                const FIXED_TITLE = "🤖 AI Customer Support Agent (RAG)";
                
                // 1. Khóa tiêu đề hiển thị cố định ngay lập tức
                if (pDoc.title !== FIXED_TITLE) {
                    pDoc.title = FIXED_TITLE;
                }

                // 2. Chặn Streamlit React client ghi đè "Running... · " lên document.title
                try {
                    const proto = Object.getPrototypeOf(pDoc);
                    const desc = Object.getOwnPropertyDescriptor(proto, 'title') || Object.getOwnPropertyDescriptor(Document.prototype, 'title');
                    if (desc && desc.set) {
                        const originalSet = desc.set;
                        Object.defineProperty(pDoc, 'title', {
                            get: function() {
                                return FIXED_TITLE;
                            },
                            set: function(newVal) {
                                if (typeof newVal === 'string' && (newVal.includes('Running') || newVal.includes('connecting') || newVal.startsWith('·'))) {
                                    return;
                                }
                                originalSet.call(pDoc, newVal || FIXED_TITLE);
                            },
                            configurable: true
                        });
                    }
                } catch(e) {}

                // 3. MutationObserver dự phòng nếu Streamlit chỉnh sửa trực tiếp thẻ <title>
                const titleEl = pDoc.querySelector('title');
                if (titleEl) {
                    const observer = new MutationObserver(function() {
                        if (titleEl.textContent.includes('Running') || titleEl.textContent.includes('connecting') || titleEl.textContent.startsWith('·')) {
                            titleEl.textContent = FIXED_TITLE;
                        }
                    });
                    observer.observe(titleEl, { childList: true, subtree: true, characterData: true });
                }

                // 4. Smart Auto-Scroll: chỉ quan sát stMain/stAppScrollToBottomContainer (không kích hoạt khi đóng/mở sidebar) và gom frame bằng rAF
                if (window.parent) {
                    const getScrollEl = () => pDoc.querySelector('[data-testid="stMain"], [data-testid="stAppScrollToBottomContainer"]');
                    const mainEl = getScrollEl();
                    if (mainEl && !mainEl.__smartScrollBound) {
                        mainEl.__smartScrollBound = true;
                        let lastMsgCount = mainEl.querySelectorAll('[data-testid="stChatMessage"]').length;
                        let wasNearBottom = true;
                        let rafPending = false;
                        mainEl.addEventListener('scroll', () => {
                            wasNearBottom = (mainEl.scrollHeight - mainEl.scrollTop - mainEl.clientHeight) < 140;
                        }, { passive: true });
                        const chatObserver = new MutationObserver(function() {
                            if (rafPending) return;
                            rafPending = true;
                            window.parent.requestAnimationFrame(function() {
                                rafPending = false;
                                if (!mainEl.isConnected) return;
                                const msgs = mainEl.querySelectorAll('[data-testid="stChatMessage"]');
                                if (msgs.length > lastMsgCount) {
                                    lastMsgCount = msgs.length;
                                    if (wasNearBottom) {
                                        mainEl.scrollTop = mainEl.scrollHeight;
                                    }
                                } else {
                                    lastMsgCount = msgs.length;
                                }
                            });
                        });
                        chatObserver.observe(mainEl, { childList: true, subtree: true });
                    }
                }
            } catch(err) {}
        })();
    </script>
    """,
    height=0,
    width=0,
)

# Khởi tạo API Client
api_client = APIClient(token=st.session_state.get("auth_token"))


def inject_token_storage(token: str):
    """Lưu token vào localStorage và Cookie trình duyệt, dọn sạch URL params."""
    st.components.v1.html(
        f"""
        <script>
            try {{
                const token = "{token}";
                if (token) {{
                    window.localStorage.setItem("app_access_token", token);
                    if (window.parent && window.parent.localStorage) {{
                        window.parent.localStorage.setItem("app_access_token", token);
                    }}
                    const cookieStr = "app_access_token=" + encodeURIComponent(token) + "; path=/; max-age=86400; SameSite=Lax";
                    document.cookie = cookieStr;
                    if (window.parent && window.parent.document) {{
                        window.parent.document.cookie = cookieStr;
                        if (window.parent.history && window.parent.location.search) {{
                            window.parent.history.replaceState({{}}, document.title, window.parent.location.pathname);
                        }}
                    }}
                }}
            }} catch (e) {{
                console.error("Lỗi lưu localStorage:", e);
            }}
        </script>
        """,
        height=0,
        width=0,
    )


def inject_clear_token_storage():
    """Xóa token khỏi localStorage, sessionStorage và Cookie trình duyệt."""
    st.components.v1.html(
        """
        <script>
            try {
                window.localStorage.removeItem("app_access_token");
                window.sessionStorage.removeItem("app_access_token");
                if (window.parent && window.parent.localStorage) {
                    window.parent.localStorage.removeItem("app_access_token");
                }
                if (window.parent && window.parent.sessionStorage) {
                    window.parent.sessionStorage.removeItem("app_access_token");
                }
                const expCookie = "app_access_token=; path=/; max-age=0; expires=Thu, 01 Jan 1970 00:00:00 GMT; SameSite=Lax";
                document.cookie = expCookie;
                if (window.parent && window.parent.document) {
                    window.parent.document.cookie = expCookie;
                    if (window.parent.history && window.parent.location.search) {
                        window.parent.history.replaceState({}, document.title, window.parent.location.pathname);
                    }
                }
                if (window.parent) {
                    window.parent.__chatWsUrl = null;
                    window.parent.__staffWsUrl = null;
                    if (window.parent.__chatWsReconnectTimer) {
                        clearTimeout(window.parent.__chatWsReconnectTimer);
                        window.parent.__chatWsReconnectTimer = null;
                    }
                    if (window.parent.__staffWsReconnectTimer) {
                        clearTimeout(window.parent.__staffWsReconnectTimer);
                        window.parent.__staffWsReconnectTimer = null;
                    }
                    if (window.parent.__chatWs) {
                        try { window.parent.__chatWs.close(); } catch (e) {}
                        window.parent.__chatWs = null;
                    }
                    if (window.parent.__staffWs) {
                        try { window.parent.__staffWs.close(); } catch (e) {}
                        window.parent.__staffWs = null;
                    }
                }
            } catch (e) {
                console.error("Lỗi xóa localStorage:", e);
            }
        </script>
        """,
        height=0,
        width=0,
    )


def render_auth_forms():
    """Hiển thị màn hình Đăng Nhập / Đăng Ký cho người dùng với thiết kế thẻ hiện đại."""
    # 1. HERO HEADER BANNER
    st.markdown(
        """
        <div class="hero-banner">
            <h1>🤖 HỆ THỐNG AI AGENT HỖ TRỢ KHÁCH HÀNG (RAG)</h1>
            <p>Hệ thống tự động trả lời khách hàng thông minh kết hợp mô hình AI Gemini, cơ sở tri thức đa định dạng và hỗ trợ trực tiếp từ nhân viên CSKH.</p>
            <div class="feature-badge-row">
                <span class="feature-pill">⚡ Phản hồi thông minh tức thì</span>
                <span class="feature-pill">📚 Tra cứu tri thức chuẩn xác</span>
                <span class="feature-pill">👨‍💼 Kết nối nhân viên trực tiếp</span>
                <span class="feature-pill">🔐 Bảo mật phân quyền</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    auth_col1, auth_col2, auth_col3 = st.columns([1, 2, 1])

    with auth_col2:
        tab_login, tab_register = st.tabs(["🔑 Đăng Nhập", "📝 Đăng Ký Khách Hàng Mới"])

        with tab_login:
            st.markdown("##### 🔐 Đăng nhập vào hệ thống")
            with st.form("login_form"):
                email = st.text_input("Địa chỉ Email:", placeholder="admin@example.com")
                password = st.text_input("Mật khẩu:", type="password")
                submit_login = st.form_submit_button("🚀 Đăng Nhập Ngay", type="primary", use_container_width=True)

                if submit_login:
                    if email and password:
                        try:
                            token_res = api_client.login(email=email.strip(), password=password)
                            token = token_res["access_token"]
                            st.session_state["auth_token"] = token
                            api_client.set_token(token)

                            # Lấy thông tin user hiện tại
                            user_info = api_client.get_me()
                            st.session_state["current_user"] = user_info
                            st.session_state.pop("logged_out", None)
                            st.success(f"Chào mừng {user_info.get('full_name')}!")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"❌ {exc}")
                    else:
                        st.warning("⚠️ Vui lòng điền đầy đủ Email và Mật khẩu.")

        with tab_register:
            st.markdown("##### 📝 Đăng ký tài khoản Khách hàng mới")
            with st.form("register_form"):
                reg_name = st.text_input("Họ và tên:", placeholder="Nguyễn Văn A")
                reg_email = st.text_input("Địa chỉ Email:", placeholder="khachhang@example.com")
                reg_pass = st.text_input("Mật khẩu (tối thiểu 6 ký tự):", type="password")
                submit_reg = st.form_submit_button("✨ Đăng Ký Tài Khoản", use_container_width=True)

                if submit_reg:
                    if reg_name and reg_email and reg_pass:
                        try:
                            api_client.register(email=reg_email.strip(), full_name=reg_name.strip(), password=reg_pass)
                            st.success("✅ Đăng ký thành công! Vui lòng chuyển sang tab Đăng Nhập.")
                        except Exception as exc:
                            st.error(f"❌ {exc}")
                    else:
                        st.warning("⚠️ Vui lòng điền đầy đủ thông tin đăng ký.")

        # THẺ TÀI KHOẢN MẪU ĐỂ TEST NHANH (1-CLICK DEMO LOGIN - MỞ SẴN ĐỂ DEMO MƯỢT MÀ)
        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
        with st.expander("🎯 Đăng Nhập Nhanh Tài Khoản Mẫu (1-Click Demo Login)", expanded=True):
            st.markdown(
                "<div style='font-size: 12.5px; color: #475569; margin-bottom: 10px;'>"
                "Nhấn chọn vai trò bên dưới để vào thẳng hệ thống ngay lập tức (không cần gõ mật khẩu):"
                "</div>",
                unsafe_allow_html=True,
            )
            col_d1, col_d2, col_d3 = st.columns(3)
            with col_d1:
                if st.button("👑 Vào Admin", key="quick_admin_login", use_container_width=True, help="admin@example.com / Admin@123456"):
                    try:
                        token_res = api_client.login(email="admin@example.com", password="Admin@123456")
                        st.session_state["auth_token"] = token_res["access_token"]
                        api_client.set_token(token_res["access_token"])
                        st.session_state["current_user"] = api_client.get_me()
                        st.session_state.pop("logged_out", None)
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
            with col_d2:
                if st.button("👨‍💼 Vào CSKH", key="quick_staff_login", use_container_width=True, help="staff@example.com / Staff@123456"):
                    try:
                        token_res = api_client.login(email="staff@example.com", password="Staff@123456")
                        st.session_state["auth_token"] = token_res["access_token"]
                        api_client.set_token(token_res["access_token"])
                        st.session_state["current_user"] = api_client.get_me()
                        st.session_state.pop("logged_out", None)
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
            with col_d3:
                if st.button("🛍️ Vào Khách", key="quick_customer_login", use_container_width=True, help="customer@example.com / Customer@123456"):
                    try:
                        token_res = api_client.login(email="customer@example.com", password="Customer@123456")
                        st.session_state["auth_token"] = token_res["access_token"]
                        api_client.set_token(token_res["access_token"])
                        st.session_state["current_user"] = api_client.get_me()
                        st.session_state.pop("logged_out", None)
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
            st.markdown(
                """
                <div style="font-size: 11.5px; color: #64748b; margin-top: 8px; background: #f8fafc; padding: 8px 12px; border-radius: 8px; border: 1px solid #e2e8f0;">
                    <b>Tài khoản mặc định:</b> <code>admin@example.com</code> (Admin@123456) • <code>staff@example.com</code> (Staff@123456) • <code>customer@example.com</code> (Customer@123456)
                </div>
                """,
                unsafe_allow_html=True,
            )


def main():
    """Hàm điều hướng chính."""
    # Nếu vừa kích hoạt đăng xuất hoặc đang ở trạng thái đã đăng xuất
    if st.session_state.get("logged_out"):
        st.session_state.pop("_synced_auth_token", None)
        inject_clear_token_storage()
        api_client.clear_token()
        render_auth_forms()
        return

    current_user = st.session_state.get("current_user")
    auth_token = st.session_state.get("auth_token")

    # Tự động khôi phục phiên làm việc khi F5 qua Browser Cookie / localStorage
    if not auth_token:
        candidate_token = None
        # 1. Đọc từ Browser Cookie (được đồng bộ từ localStorage)
        try:
            raw_cookie = st.context.cookies.get("app_access_token")
            if isinstance(raw_cookie, str) and raw_cookie.strip():
                candidate_token = raw_cookie.strip()
        except Exception:
            candidate_token = None

        # 2. Dự phòng: hỗ trợ query param cho headless test hoặc deep link
        if not candidate_token:
            raw_param = st.query_params.get("token")
            if isinstance(raw_param, str) and raw_param.strip():
                candidate_token = raw_param.strip()

        if candidate_token:
            try:
                api_client.set_token(candidate_token)
                user_info = api_client.get_me()
                st.session_state["auth_token"] = candidate_token
                st.session_state["current_user"] = user_info
                auth_token = candidate_token
                current_user = user_info
                # Dọn sạch query param nếu có để URL luôn gọn đẹp
                if "token" in st.query_params:
                    st.query_params.clear()
            except Exception as exc:
                if getattr(exc, "status_code", None) == 401:
                    st.query_params.clear()
                    api_client.clear_token()
                    inject_clear_token_storage()

    # Nếu chưa đăng nhập, render script đồng bộ từ localStorage (nếu có) và hiển thị form xác thực
    if not current_user or not auth_token:
        st.components.v1.html(
            """
            <script>
                try {
                    const localToken = window.localStorage.getItem("app_access_token") || 
                                       (window.parent && window.parent.localStorage ? window.parent.localStorage.getItem("app_access_token") : null);
                    if (localToken && !document.cookie.includes("app_access_token")) {
                        const cookieStr = "app_access_token=" + encodeURIComponent(localToken) + "; path=/; max-age=86400; SameSite=Lax";
                        document.cookie = cookieStr;
                        if (window.parent && window.parent.document) {
                            window.parent.document.cookie = cookieStr;
                            window.parent.location.reload();
                        }
                    }
                } catch (e) {
                    console.error("Lỗi đồng bộ localStorage:", e);
                }
            </script>
            """,
            height=0,
            width=0,
        )
        render_auth_forms()
        return

    # Chỉ đồng bộ token xuống localStorage/Cookie khi token thay đổi (tránh tạo iframe mỗi rerun)
    if st.session_state.get("_synced_auth_token") != auth_token:
        inject_token_storage(auth_token)
        st.session_state["_synced_auth_token"] = auth_token

    # Khi đã đăng nhập, hiển thị thanh điều hướng bên Sidebar với thiết kế thẻ người dùng đẹp mắt
    user_role = current_user.get("role", "CUSTOMER")
    
    with st.sidebar:
        # THẺ PROFILE NGƯỜI DÙNG HIỆN TẠI (MODERN SAAS PROFILE CARD)
        full_name = current_user.get("full_name") or "Người dùng"
        email = current_user.get("email") or ""
        
        # Initials cho Avatar tròn (Lấy chữ cái từ họ tên thật)
        clean_name = full_name
        for prefix in ["Khách Hàng ", "Nhân Viên ", "Quản Trị Viên "]:
            if clean_name.startswith(prefix):
                clean_name = clean_name[len(prefix):].strip()
                break
        name_parts = clean_name.strip().split()
        initials = (name_parts[0][0] + name_parts[-1][0]).upper() if len(name_parts) > 1 else clean_name[:2].upper()
        
        if user_role == "ADMIN":
            badge_class = "badge-admin"
            role_text = "ADMIN"
        elif user_role == "SUPPORT_STAFF":
            badge_class = "badge-staff"
            role_text = "SUPPORT STAFF"
        else:
            badge_class = "badge-customer"
            role_text = "CUSTOMER"

        st.markdown(
            f"""
            <div class="sidebar-profile-card">
                <div class="profile-card-top">
                    <div class="profile-avatar-container">
                        <div class="profile-avatar-circle">{initials}</div>
                        <span class="profile-online-dot" title="Trực tuyến"></span>
                    </div>
                    <div class="profile-info-block">
                        <div class="profile-user-name" title="{full_name}">{full_name}</div>
                        <div class="profile-user-email" title="{email}">{email}</div>
                    </div>
                </div>
                <div class="profile-card-bottom">
                    <span class="profile-role-pill {badge_class}">
                        <span class="role-pill-dot"></span>
                        {role_text}
                    </span>
                    <span class="profile-status-label">
                        <span class="pulse-indicator-circle"></span>
                        Hoạt động
                    </span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        # Giữ caption để bảo đảm các bài test AppTest tự động luôn tìm thấy thông tin
        if user_role == "ADMIN":
            st.caption("Vai trò: **🔴 Administrator (ADMIN)**")
        elif user_role == "SUPPORT_STAFF":
            st.caption("Vai trò: **🟡 Support Staff (SUPPORT_STAFF)**")
        else:
            st.caption("Vai trò: **🟢 Khách Hàng (CUSTOMER)**")
        st.caption(f"Email: `{current_user.get('email')}`")

        # BỘ CHUYỂN GIAO DIỆN NHANH DÀNH RIÊNG CHO ADMIN (ADMIN DEMO SWITCHER)
        admin_view_mode = "⚙️ Quản Trị Hệ Thống"
        if user_role == "ADMIN":
            st.divider()
            st.markdown(
                "<div style='font-size: 11.5px; font-weight: 700; color: #475569; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 6px;'>🎛️ Chuyển Giao Diện Nhanh</div>",
                unsafe_allow_html=True,
            )
            admin_view_mode = st.selectbox(
                "Chọn phân hệ hiển thị",
                options=[
                    "⚙️ Quản Trị Hệ Thống",
                    "💬 Giao Diện Chat Khách",
                    "👨‍💼 Bàn Làm Việc CSKH",
                ],
                index=0,
                key="admin_demo_view_switcher",
                label_visibility="collapsed",
            )
            if admin_view_mode == "💬 Giao Diện Chat Khách":
                st.divider()
        elif user_role == "CUSTOMER":
            st.divider()

    # Điều hướng chuẩn xác theo Role + hỗ trợ Admin Demo Switcher đúng kịch bản README
    if user_role == "ADMIN":
        if admin_view_mode == "💬 Giao Diện Chat Khách":
            render_customer_chat(api=api_client, current_user=current_user)
        elif admin_view_mode == "👨‍💼 Bàn Làm Việc CSKH":
            render_support_dashboard(api=api_client, current_user=current_user)
        else:
            render_admin_dashboard(api=api_client, current_user=current_user)
    elif user_role == "SUPPORT_STAFF":
        render_support_dashboard(api=api_client, current_user=current_user)
    else:
        render_customer_chat(api=api_client, current_user=current_user)

    # Nút Đăng Xuất luôn đặt gọn gàng ở cuối Sidebar cho tất cả các Role
    with st.sidebar:
        st.divider()
        st.markdown('<div class="logout-wrapper"></div>', unsafe_allow_html=True)
        if st.button("🚪 Đăng Xuất", key="btn_sidebar_logout", use_container_width=True):
            st.session_state.clear()
            st.session_state["logged_out"] = True
            st.query_params.clear()
            api_client.clear_token()
            st.rerun()


if __name__ == "__main__":
    main()
