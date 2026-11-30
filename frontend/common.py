"""
frontend/common.py  —  Thanh phan DUNG CHUNG cua giao dien (MODULE M2, phu trach: Minh)
=======================================================================================
Ngon ngu thiet ke "Pho co Hoi An":
  - Nen giay do nga, chu muc nau den; diem nhan do den long, vang tuong co,
    xanh cua go; duong vien manh, goc vuong vua phai - khong emoji, khong mau ruc.
  - Tieu de chu co chan Cormorant Garamond, noi dung Be Vietnam Pro.
Moi trang chi can:   from common import page_header, kpi, kpi_row, ...
"""

import os
import sys
from datetime import datetime, timedelta

import requests
import streamlit as st

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))  # de import backend.report_export

try:
    import plotly.graph_objects as go  # noqa: F401
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

API_BASE = os.environ.get("SMARTCAU_API", "http://127.0.0.1:8000")   # giao dien (chay o may chu) goi backend


def public_api_base() -> str:
    """Dia chi backend DUNG CHO TRINH DUYET cua nguoi xem. Khi API_BASE la 127.0.0.1 ma nguoi xem
    mo web tu may khac (vd http://192.168.1.10:8501), doi 127.0.0.1 thanh dia chi ho dang dung."""
    from urllib.parse import urlparse
    u = urlparse(API_BASE)
    if u.hostname not in ("127.0.0.1", "localhost"):
        return API_BASE
    try:
        host = (st.context.headers.get("Host") or "").split(":")[0]
    except Exception:
        host = ""
    if not host or host in ("127.0.0.1", "localhost"):
        return API_BASE
    return f"{u.scheme}://{host}:{u.port or 8000}"

# ------------------------------------------------------------------- bang mau
C = {
    "ink": "#1F1A17", "muted": "#776B5F", "line": "#E3D9C8", "paper": "#F5F0E6", "surface": "#FFFDF8",
    "oxblood": "#7D2318", "gold": "#A8812F", "teal": "#2E5B58", "wood": "#5A3E2B", "stone": "#B9AE9F",
    "ok": "#3C6E47", "warn": "#B07A12", "danger": "#8E2418",
}
COLORS = {"primary": C["oxblood"], "ochre": C["gold"], "moss": C["ok"], "blue": C["teal"], "danger": C["danger"],
          "warn": C["warn"], "ok": C["ok"], "ink": C["ink"], "muted": C["muted"], "wood": C["wood"], "stone": C["stone"]}
SERIES = [C["oxblood"], C["gold"], C["teal"], C["wood"], "#8C7B6A", "#C4A77D"]

# ------------------------------------------------------------ nhan tieng Viet
GENDER_VI = {"Man": "Nam", "Woman": "Nữ", None: "Không xác định"}
ORIGIN_VI = {"Trong nuoc": "Trong nước/châu Á", "Nuoc ngoai": "Quốc tế", None: "Chưa rõ"}
AGE_ORDER = ["0-5", "6-12", "13-17", "18-24", "25-34", "35-44", "45-54", "55-64", "65-69", "70+"]
ROLE_VI = {"admin": "Quản trị viên", "quan_ly": "Quản lý", "nguoi_truc": "Người trực"}
STATUS_META = {
    "OK": {"label": "Bình thường", "tone": "ok"},
    "WARNING": {"label": "Cảnh báo Vàng", "tone": "warn"},
    "ALERT": {"label": "Vàng · đang xác nhận", "tone": "warn"},
    "CRITICAL": {"label": "Cảnh báo Đỏ · Quá tải", "tone": "danger"},
}


# ------------------------------------------------------------------- theme
def apply_theme():
    st.markdown(_THEME_CSS, unsafe_allow_html=True)


_THEME_CSS_RAW = (
        """
        <link rel="preconnect" href="https://fonts.googleapis.com">
        <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@300;400;500;600;700&family=Cormorant+Garamond:wght@500;600;700&display=swap" rel="stylesheet">
        <style>
        :root { --ink:#1F1A17; --muted:#776B5F; --line:#E3D9C8; --paper:#F5F0E6; --surface:#FFFDF8;
                --oxblood:#7D2318; --gold:#A8812F; --teal:#2E5B58; --wood:#5A3E2B;
                --ok:#3C6E47; --warn:#B07A12; --danger:#8E2418;
                --serif:'Cormorant Garamond', 'Times New Roman', serif; --sans:'Be Vietnam Pro', system-ui, sans-serif; }
        html, body, .stApp, button, input, textarea, select, [data-testid="stMarkdownContainer"] { font-family: var(--sans) !important; }
        .stApp { background: var(--paper); color: var(--ink); }
        .block-container { padding-top: 2.2rem; padding-bottom: 4rem; max-width: 1240px; }
        h1, h2, h3, h4 { font-family: var(--serif) !important; color: var(--ink); font-weight: 600; letter-spacing: .005em; }
        [data-testid="stHeader"] { background: transparent; }

        /* --- sidebar go sam --- */
        [data-testid="stSidebar"] { border-right: 1px solid #3A2E25; }
        [data-testid="stSidebarNav"] [data-testid="stNavSectionHeader"], [data-testid="stSidebarNav"] header {
            font-size: .68rem !important; letter-spacing: .2em; text-transform: uppercase; color: #A8812F !important; font-weight: 600; }
        [data-testid="stSidebarNav"] a { border-radius: 2px; }
        [data-testid="stSidebarNav"] a[aria-current="page"] { background: rgba(168,129,47,.16); box-shadow: inset 2px 0 0 #C9A45C; }
        [data-testid="stSidebarNav"] a span { font-size: .9rem; }
        .sc-user { border-top: 1px solid #3A2E25; padding: 14px 2px 6px; margin-top: 8px; font-size: .85rem; color: #EDE4D3; }
        .sc-user .role { color: #B8AA95; font-size: .78rem; letter-spacing: .04em; }
        .sc-user .dot { display:inline-block; width:7px; height:7px; border-radius:50%; margin-right:6px; vertical-align: 1px; }

        /* --- tieu de trang --- */
        .sc-head { margin: 0 0 26px 0; }
        .sc-eyebrow { font-size: .72rem; letter-spacing: .24em; text-transform: uppercase; color: var(--gold); font-weight: 600; }
        .sc-title { font-family: var(--serif); font-size: 2.45rem; line-height: 1.08; font-weight: 600; color: var(--ink); margin: 4px 0 6px; }
        .sc-sub { color: var(--muted); font-size: .95rem; font-weight: 300; max-width: 760px; }
        .sc-rule { display:flex; align-items:center; gap:10px; margin-top: 16px; }
        .sc-rule::before { content:""; height:1px; width:44px; background: var(--oxblood); }
        .sc-rule::after { content:""; height:1px; flex:1; background: var(--line); }
        .sc-rule span { width:6px; height:6px; transform: rotate(45deg); background: var(--gold); }
        .sc-section { font-family: var(--serif); font-size: 1.45rem; font-weight: 600; margin: 28px 0 10px; color: var(--ink);
                      border-bottom: 1px solid var(--line); padding-bottom: 6px; }
        .sc-section small { font-family: var(--sans); font-size: .8rem; color: var(--muted); font-weight: 300; margin-left: 10px; }

        /* --- the so lieu --- */
        .sc-kpis { display:grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 0; margin: 4px 0 18px;
                   border: 1px solid var(--line); background: var(--surface); }
        .sc-kpi { padding: 18px 20px 16px; border-right: 1px solid var(--line); position: relative; }
        .sc-kpi:last-child { border-right: none; }
        .sc-kpi::before { content:""; position:absolute; left:20px; top:0; width:28px; height:2px; background: var(--line); }
        .sc-kpi.ok::before { background: var(--ok); } .sc-kpi.warn::before { background: var(--warn); }
        .sc-kpi.danger::before { background: var(--danger); } .sc-kpi.primary::before { background: var(--oxblood); }
        .sc-kpi.info::before { background: var(--teal); }
        .sc-kpi-label { color: var(--muted); font-size: .7rem; font-weight: 600; letter-spacing: .14em; text-transform: uppercase; }
        .sc-kpi-value { font-size: 2.05rem; font-weight: 500; color: var(--ink); line-height: 1.15; margin-top: 8px;
                        font-variant-numeric: tabular-nums lining-nums; letter-spacing: -.01em; }
        .sc-kpi-value small { font-size: .95rem; color: var(--muted); font-weight: 300; }
        .sc-kpi-sub { color: var(--muted); font-size: .82rem; margin-top: 4px; font-weight: 300; }

        /* --- nhan trang thai --- */
        .sc-badge { display:inline-flex; align-items:center; gap:7px; padding: 3px 10px; border-radius: 2px; font-size: .74rem;
                    font-weight: 600; letter-spacing: .06em; text-transform: uppercase; border: 1px solid; white-space: nowrap; }
        .sc-badge::before { content:""; width:6px; height:6px; border-radius:50%; background: currentColor; }
        .sc-badge.ok { color: var(--ok); border-color: #C9D9CC; background: #F1F6F1; }
        .sc-badge.warn { color: #8A5E0B; border-color: #E8D6AE; background: #FBF4E4; }
        .sc-badge.danger { color: var(--danger); border-color: #E6C3BC; background: #FAEEEB; }
        .sc-badge.info { color: var(--teal); border-color: #C5D6D4; background: #EFF5F4; }
        .sc-badge.muted { color: var(--muted); border-color: var(--line); background: var(--surface); }

        .sc-bar { height: 6px; background: #EAE2D4; margin: 8px 0 6px; }
        .sc-bar > div { height: 100%; transition: width .4s; }
        .sc-meta { display:flex; justify-content: space-between; font-size: .8rem; color: var(--muted); letter-spacing: .02em; }
        .sc-note { border-left: 2px solid var(--gold); background: rgba(168,129,47,.06); padding: 10px 16px;
                   color: #5F554B; font-size: .86rem; line-height: 1.6; margin: 10px 0; }
        .sc-alert { padding: 13px 18px; margin-bottom: 14px; font-size: .95rem; border-left: 3px solid; }
        .sc-alert b { font-weight: 600; letter-spacing: .02em; }
        .sc-alert.danger { background: var(--oxblood); border-color: #C9A45C; color: #FBF4E8; }
        .sc-alert.warn { background: #F7EBCF; border-color: var(--warn); color: #5B3F07; }
        .sc-alert.info { background: #E7EFEE; border-color: var(--teal); color: #23443F; }
        .sc-item { border: 1px solid var(--line); background: var(--surface); padding: 12px 16px; margin-bottom: 8px; }
        .sc-item.danger { border-left: 3px solid var(--danger); }
        .sc-item .t { font-weight: 600; } .sc-item .m { color: var(--muted); font-size: .82rem; margin-top: 2px; }
        .sc-empty { color: var(--muted); font-size: .88rem; padding: 18px 0; font-style: italic; font-family: var(--serif); font-size: 1.05rem; }

        /* --- hinh camera truc tiep --- */
        .sc-live { position: relative; background: #14110F; border: 1px solid var(--line); aspect-ratio: 16 / 9;
                   max-height: 62vh; width: 100%; overflow: hidden; margin: 12px 0 12px; }
        .sc-live img { width: 100%; height: 100%; object-fit: contain; display: block; }
        .sc-live .tag { position: absolute; top: 10px; left: 10px; display: inline-flex; align-items: center; gap: 7px;
                        padding: 3px 10px; background: rgba(20,17,15,.72); color: #FBF4E8; border: 1px solid rgba(255,255,255,.16);
                        font-size: .68rem; font-weight: 600; letter-spacing: .16em; text-transform: uppercase; }
        .sc-live .tag::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: #D0453A;
                                animation: sc-pulse 1.6s ease-in-out infinite; }
        @keyframes sc-pulse { 50% { opacity: .25; } }
        .sc-live .full { position: absolute; top: 10px; right: 10px; }
        .sc-live .full a { display: inline-block; padding: 3px 10px; background: rgba(20,17,15,.72); color: #FBF4E8 !important;
                           border: 1px solid rgba(255,255,255,.16); font-size: .7rem; font-weight: 500; letter-spacing: .06em;
                           text-decoration: none !important; }
        .sc-live .full a:hover { background: var(--oxblood); }
        .sc-live.off { background: repeating-linear-gradient(135deg, var(--surface) 0 12px, #F4EEE3 12px 24px);
                       display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px;
                       text-align: center; padding: 0 24px; }
        .sc-live.off svg { width: 34px; height: 34px; opacity: .5; }
        .sc-live.off .t { font-family: var(--serif); font-size: 1.15rem; font-style: italic; color: var(--muted); }
        .sc-live.off .m { font-size: .8rem; color: var(--muted); font-weight: 300; }
        .sc-specs { display: grid; grid-template-columns: max-content 1fr; gap: 6px 22px; margin: 2px 0 4px; }
        .sc-specs.wide { grid-template-columns: max-content 1fr max-content 1fr; }
        .sc-specs span { font-size: .84rem; line-height: 1.45; }
        .sc-specs .k { color: var(--muted); font-weight: 400; }
        .sc-specs .v { color: var(--ink); font-weight: 500; overflow-wrap: anywhere; }
        .sc-camsub { color: var(--muted); font-size: .82rem; font-weight: 300; margin-top: 6px; }

        /* --- the Streamlit --- */
        div[data-testid="stVerticalBlockBorderWrapper"] { background: var(--surface); border-radius: 0 !important; border-color: var(--line) !important; }
        div[data-testid="stForm"] { background: var(--surface); border-radius: 0; border-color: var(--line); }
        .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] button {
            border-radius: 2px; font-weight: 500; letter-spacing: .02em; border-color: #CFC3AF; }
        .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {
            background: var(--oxblood); border-color: var(--oxblood); color: #FBF4E8; }
        .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover { background: #63190F; border-color: #63190F; }
        /* o nhap lieu: nen + vien dat o .streamlit/config.toml (secondaryBackgroundColor, showWidgetBorder) */
        [data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] { border-radius: 2px !important; }
        [data-testid="stWidgetLabel"] p { font-size: .82rem; font-weight: 500; color: #4E453D; letter-spacing: .01em; }
        [data-testid="stDataFrame"] { border: 1px solid var(--line); }
        [data-baseweb="tab-list"] { gap: 24px; border-bottom: 1px solid var(--line); }
        [data-baseweb="tab"] { font-weight: 500; letter-spacing: .02em; }
        [data-testid="stCaptionContainer"] { color: var(--muted); }

        /* --- chuyen dong: so dem chay, thanh suc chua truot, mau theo muc canh bao doi mem --- */
        @property --sc-n { syntax: '<integer>'; initial-value: 0; inherits: false; }
        .sc-count { --sc-n: var(--to); counter-reset: scn var(--sc-n); font-variant-numeric: tabular-nums; }
        .sc-count::after { content: counter(scn); }
        .sc-count.a { animation: sc-count-a .7s cubic-bezier(.2,.7,.3,1) both; }
        .sc-count.b { animation: sc-count-b .7s cubic-bezier(.2,.7,.3,1) both; }
        @keyframes sc-count-a { from { --sc-n: var(--from); } to { --sc-n: var(--to); } }
        @keyframes sc-count-b { from { --sc-n: var(--from); } to { --sc-n: var(--to); } }
        .sc-pop.a { animation: sc-pop-a .5s ease-out; } .sc-pop.b { animation: sc-pop-b .5s ease-out; }
        @keyframes sc-pop-a { 40% { transform: translateY(-3px) scale(1.04); } }
        @keyframes sc-pop-b { 40% { transform: translateY(-3px) scale(1.04); } }
        .sc-tone { --c: var(--c1); border-color: var(--c) !important; }
        .sc-tone.a { animation: sc-tone-a .9s ease both; } .sc-tone.b { animation: sc-tone-b .9s ease both; }
        @keyframes sc-tone-a { from { --c: var(--c0); } to { --c: var(--c1); } }
        @keyframes sc-tone-b { from { --c: var(--c0); } to { --c: var(--c1); } }
        @property --c { syntax: '<color>'; initial-value: #3C6E47; inherits: true; }

        /* --- khoi "Tren cau luc nay" --- */
        .sc-hero { background: var(--surface); border: 1px solid var(--line); border-top: 4px solid var(--c);
                   display: grid; grid-template-columns: 1.35fr 1fr; gap: 8px 28px; padding: 18px 22px 16px; }
        .sc-hero .viz { min-width: 0; }
        .sc-hero .num { font-size: 4.2rem; line-height: 1; font-weight: 500; color: var(--c); letter-spacing: -.02em;
                        display: inline-block; }
        .sc-hero .cap { font-size: 1.5rem; color: var(--muted); font-weight: 300; margin-left: 6px; }
        .sc-hero .guide { font-size: 1.02rem; font-weight: 600; color: var(--ink); margin-top: 10px; letter-spacing: .01em; }
        .sc-hero .guide span { color: var(--c); }
        .sc-hero .hint { color: var(--muted); font-size: .86rem; font-weight: 300; margin-top: 2px; }
        .sc-hero .badges { margin-top: 12px; display: flex; gap: 8px; flex-wrap: wrap; }
        .sc-stale { display: inline-flex; align-items: center; gap: 7px; margin: 10px 0 14px; padding: 4px 10px; font-size: .8rem;
                    color: #8A5E0B; background: #FBF4E4; border: 1px solid #E8D6AE; }
        .sc-stale::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: var(--warn);
                            animation: sc-pulse 1.4s ease-in-out infinite; }
        .sc-fresh { margin: 10px 0 14px; font-size: .78rem; color: var(--muted); letter-spacing: .02em; }
        .sc-fresh::before { content: "●"; color: var(--ok); margin-right: 6px; font-size: .7rem; animation: sc-pulse 2s ease-in-out infinite; }
        @media (max-width: 900px) { .sc-hero { grid-template-columns: 1fr; } }

        /* thanh suc chua co moc Vang / Do */
        .sc-gauge { position: relative; height: 10px; background: #EAE2D4; margin: 16px 0 22px; }
        .sc-gauge .fill { position: absolute; left: 0; top: 0; bottom: 0; width: var(--w1); background: var(--c); }
        .sc-gauge .fill.a { animation: sc-w-a .8s cubic-bezier(.2,.7,.3,1) both; }
        .sc-gauge .fill.b { animation: sc-w-b .8s cubic-bezier(.2,.7,.3,1) both; }
        @keyframes sc-w-a { from { width: var(--w0); } to { width: var(--w1); } }
        @keyframes sc-w-b { from { width: var(--w0); } to { width: var(--w1); } }
        .sc-gauge .mark { position: absolute; top: -4px; bottom: -4px; width: 2px; background: var(--ink); opacity: .55; }
        .sc-gauge .mark i { position: absolute; top: 16px; transform: translateX(-50%); font-style: normal; font-size: .68rem;
                            letter-spacing: .08em; color: var(--muted); white-space: nowrap; }

        /* --- the su co --- */
        .sc-inc { border-left: 4px solid var(--c); padding-left: 14px; }
        .sc-inc.new { animation: sc-flash 1.1s ease-in-out 6; }
        @keyframes sc-flash { 50% { background: rgba(142,36,24,.10); box-shadow: 0 0 0 3px rgba(142,36,24,.18); } }
        .sc-timer { display: inline-flex; align-items: center; gap: 8px; padding: 4px 12px; font-size: .82rem; font-weight: 600;
                    letter-spacing: .06em; color: #FBF4E8; background: var(--danger); font-variant-numeric: tabular-nums; }
        .sc-timer::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: #FBF4E8;
                            animation: sc-pulse 1s ease-in-out infinite; }
        .sc-acked { display: inline-block; padding: 6px 12px; font-size: .88rem; color: #24452C; background: #EEF5EF;
                    border: 1px solid #C9D9CC; margin-top: 8px; animation: sc-in .45s ease-out; }
        .sc-acked b { font-weight: 600; }
        @keyframes sc-in { from { opacity: 0; transform: translateY(4px); } }
        .sc-steps { display: flex; align-items: flex-start; margin: 14px 0 4px; max-width: 620px; }
        .sc-step { flex: 1; position: relative; padding-top: 18px; font-size: .78rem; color: var(--muted); }
        .sc-step::before { content: ""; position: absolute; top: 4px; left: 0; width: 11px; height: 11px; border-radius: 50%;
                           border: 2px solid var(--stone, #B9AE9F); background: var(--surface); z-index: 1; }
        .sc-step::after { content: ""; position: absolute; top: 9px; left: 13px; right: 4px; height: 2px; background: var(--line); }
        .sc-step:last-child::after { display: none; }
        .sc-step b { display: block; color: var(--ink); font-size: .8rem; letter-spacing: .04em; font-weight: 600; }
        .sc-step.done::before { background: var(--ok); border-color: var(--ok); }
        .sc-step.done::after { background: var(--ok); opacity: .5; }
        .sc-step.now::before { background: var(--danger); border-color: var(--danger); animation: sc-pulse 1.2s ease-in-out infinite; }
        .sc-confirm { border: 1px solid #E6C3BC; background: #FAEEEB; padding: 10px 14px; font-size: .88rem; color: #5B1A12; margin-top: 6px; }

        /* --- trang thai trong co huong dan --- */
        .sc-empty-box { border: 1px dashed #D5C8B2; background: repeating-linear-gradient(135deg, var(--surface) 0 14px, #FAF6EE 14px 28px);
                        padding: 22px 24px; margin: 8px 0 10px; }
        .sc-empty-box .t { font-family: var(--serif); font-size: 1.3rem; font-weight: 600; color: var(--ink); }
        .sc-empty-box .m { color: var(--muted); font-size: .88rem; margin-top: 4px; line-height: 1.6; max-width: 760px; }
        .sc-empty-box .nums { display: flex; gap: 28px; margin-top: 12px; flex-wrap: wrap; }
        .sc-empty-box .nums div { font-size: .74rem; letter-spacing: .12em; text-transform: uppercase; color: var(--muted); }
        .sc-empty-box .nums b { display: block; font-family: var(--sans); font-size: 1.6rem; font-weight: 500; color: var(--ink);
                                letter-spacing: 0; text-transform: none; }

        /* --- khung cho (skeleton) khi dang tai --- */
        .sc-skel { background: linear-gradient(90deg, #EEE6D8 0%, #F7F2E9 40%, #EEE6D8 80%); background-size: 300% 100%;
                   animation: sc-shimmer 1.3s linear infinite; }
        @keyframes sc-shimmer { from { background-position: 100% 0; } to { background-position: -50% 0; } }

        /* --- vach mau muc canh bao tren dau moi trang --- */
        .stApp::before { content: ""; position: fixed; top: 0; left: 0; right: 0; height: 3px; z-index: 999990;
                         background: var(--sc-level, transparent); transition: background .8s ease; pointer-events: none; }
        @media (prefers-reduced-motion: reduce) {
            .sc-count.a, .sc-count.b, .sc-gauge .fill, .sc-tone.a, .sc-tone.b, .sc-inc.new, .sc-pop.a, .sc-pop.b { animation: none !important; } }
        </style>
        """
)
# Bo dong trong: dong trong lam Markdown cua Streamlit ngat khoi <style> va in CSS ra man hinh.
_THEME_CSS = "\n".join(line for line in _THEME_CSS_RAW.splitlines() if line.strip())


# ------------------------------------------------------------- thanh phan
def page_header(eyebrow: str, title: str, subtitle: str = ""):
    st.markdown(f'<div class="sc-head"><div class="sc-eyebrow">{eyebrow}</div><div class="sc-title">{title}</div>'
                f'<div class="sc-sub">{subtitle}</div><div class="sc-rule"><span></span></div></div>',
                unsafe_allow_html=True)


def section(title: str, small: str = ""):
    st.markdown(f'<div class="sc-section">{title}' + (f"<small>{small}</small>" if small else "") + "</div>",
                unsafe_allow_html=True)


def fmt_int(n) -> str:
    return "–" if n is None else f"{int(n):,}".replace(",", ".")


def fmt_pct(v) -> str:
    return "–" if v is None else f"{v:.0f}%" if float(v).is_integer() else f"{v:.1f}%"


def kpi(label: str, value, sub: str = "", tone: str = "") -> str:
    return (f'<div class="sc-kpi {tone}"><div class="sc-kpi-label">{label}</div>'
            f'<div class="sc-kpi-value">{value}</div><div class="sc-kpi-sub">{sub}</div></div>')


def kpi_row(cards):
    st.markdown('<div class="sc-kpis">' + "".join(cards) + "</div>", unsafe_allow_html=True)


def badge(text: str, tone: str = "muted") -> str:
    return f'<span class="sc-badge {tone}">{text}</span>'


def status_badge(code: str) -> str:
    m = STATUS_META.get(code, STATUS_META["OK"])
    return badge(m["label"], m["tone"])


def note(text: str):
    st.markdown(f'<div class="sc-note">{text}</div>', unsafe_allow_html=True)


def alert_box(text: str, tone: str = "danger"):
    st.markdown(f'<div class="sc-alert {tone}">{text}</div>', unsafe_allow_html=True)


def empty(text: str):
    st.markdown(f'<div class="sc-empty">{text}</div>', unsafe_allow_html=True)


def empty_state(title: str, text: str = "", nums=None):
    """Bang / bieu do trong NHUNG noi ro vi sao va lam gi tiep. nums: [(nhan, gia tri), ...] de dat so canh nhau."""
    n = "".join(f"<div>{k}<b>{v}</b></div>" for k, v in (nums or []))
    st.markdown(f'<div class="sc-empty-box"><div class="t">{title}</div>' + (f'<div class="m">{text}</div>' if text else "")
                + (f'<div class="nums">{n}</div>' if n else "") + "</div>", unsafe_allow_html=True)


def no_profiles_explainer(rng, key):
    """Trong ky KHONG co ho so nhan dien: dat so luot vao cau ben canh de biet la camera co dem nhung khong nhan dien."""
    bs = safe_get("/bridge/stats", {"group": "day", "date_from": rng[0].isoformat(), "date_to": rng[1].isoformat()}) or {}
    entries = bs.get("total_entries") or 0
    if entries:
        text = (f"Hai camera đã đếm {fmt_int(entries)} lượt vào cầu nhưng chưa ghi hồ sơ nhận diện nào. Thường do camera "
                "đang chạy với <code style='white-space:nowrap'>--no-demographics</code>, hoặc bộ nhận diện chưa nạp được (cửa sổ camera ghi "
                "“Nhận diện: LỖI”).")
    else:
        text = "Trong kỳ này camera cũng chưa đếm được lượt vào cầu nào. Thử chọn khoảng thời gian khác."
    empty_state("Chưa có hồ sơ khách trong kỳ", text,
                [("Lượt vào cầu", fmt_int(entries)), ("Hồ sơ nhận diện", "0")])
    if entries and st.button("Xem lượt qua cầu", icon=":material/swap_horiz:", key=f"goto_lq_{key}"):
        st.session_state["range_day"] = (rng[0], rng[1])   # trang Luot qua cau mo dung ky dang xem
        st.switch_page("views/luot_qua_cau.py")


def skeleton(rows=(("100%", 180),), gap=10):
    """Khung cho nhap nhay trong luc dang tai du lieu (thay cho man hinh trong)."""
    return "".join(f'<div class="sc-skel" style="width:{w};height:{h}px;margin-bottom:{gap}px"></div>' for w, h in rows)


# ------------------------------------------------------------- chuyen dong
def _anim(key: str, value):
    """Giu (gia tri cu, gia tri moi, pha a/b) on dinh cho toi khi gia tri doi.
    Doi pha a<->b moi lan gia tri doi -> trinh duyet chay lai hieu ung; khong doi -> HTML giu nguyen, khong chay lai."""
    k = f"_anim_{key}"
    prev = st.session_state.get(k)
    if prev is None:
        prev = (value, value, "a")
    elif prev[1] != value:
        prev = (prev[1], value, "b" if prev[2] == "a" else "a")
    st.session_state[k] = prev
    return prev


def count_up(key: str, value: int, start_from_zero: bool = True) -> str:
    """So dem chay muot tu so cu toi so moi (14 -> 15). Lan dau mo trang chay tu 0."""
    value = int(value or 0)
    if start_from_zero and f"_anim_{key}" not in st.session_state:
        st.session_state[f"_anim_{key}"] = (0, 0, "b")
    old, new, ph = _anim(key, value)
    return f'<span class="sc-count {ph}" style="--from:{int(old)};--to:{int(new)}" role="text" aria-label="{new}"></span>'


def tone_style(key: str, color: str) -> tuple:
    """Mau theo muc canh bao doi mem (Xanh -> Vang -> Do). Tra ve (class, style) gan vao khoi co .sc-tone."""
    old, new, ph = _anim(key, color)
    return f"sc-tone {ph}", f"--c0:{old};--c1:{new}"


def width_style(key: str, pct: float) -> tuple:
    old, new, ph = _anim(key, round(float(pct), 1))
    return ph, f"--w0:{old}%;--w1:{new}%"


def pop_class(key: str, value) -> str:
    return f"sc-pop {_anim(key, value)[2]}"


def flash(text: str, icon: str = ":material/check_circle:"):
    """Thong bao nho SAU thao tac luu. Goi truoc st.rerun(); hien o lan chay ke tiep (show_flash)."""
    st.session_state.setdefault("_flash", []).append((text, icon))


def show_flash():
    for text, icon in st.session_state.pop("_flash", []):
        st.toast(text, icon=icon)


def style_fig(fig, height=320, legend=True):
    fig.update_layout(height=height, margin=dict(l=4, r=4, t=26, b=4), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Be Vietnam Pro, sans-serif", color=C["ink"], size=12),
                      colorway=SERIES, showlegend=legend, bargap=0.35,
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text="", font=dict(size=12)),
                      hoverlabel=dict(font_family="Be Vietnam Pro, sans-serif", bgcolor=C["surface"]))
    fig.update_xaxes(gridcolor="#ECE4D6", zeroline=False, linecolor=C["line"], tickfont=dict(color=C["muted"]))
    fig.update_yaxes(gridcolor="#ECE4D6", zeroline=False, linecolor=C["line"], tickfont=dict(color=C["muted"]))
    return fig


# ------------------------------------------------------------------- thoi gian
@st.cache_data(ttl=300, show_spinner=False)
def utc_offset_hours() -> float:
    try:
        return float(requests.get(f"{API_BASE}/health", timeout=3).json().get("utc_offset_hours", 7))
    except Exception:
        return 7.0


def to_local(iso_utc):
    if not iso_utc:
        return None
    return datetime.fromisoformat(str(iso_utc).replace("Z", "")) + timedelta(hours=utc_offset_hours())


def fmt_time(iso_utc, fmt="%H:%M:%S %d/%m/%Y") -> str:
    dt = to_local(iso_utc)
    return dt.strftime(fmt) if dt else "–"


def fmt_duration(seconds) -> str:
    if seconds is None:
        return "–"
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds} giây"
    m, s = divmod(seconds, 60)
    if m < 60:
        return f"{m} phút {s:02d} giây"
    h, m = divmod(m, 60)
    return f"{h} giờ {m:02d} phút"


def fmt_mmss(seconds) -> str:
    """Thoi luong gon cho o KPI: 1:49 phut / 45 giay."""
    if seconds is None:
        return "–"
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds}<small> giây</small>"
    m, s = divmod(seconds, 60)
    return f"{m}:{s:02d}<small> phút</small>"


def local_now():
    return datetime.utcnow() + timedelta(hours=utc_offset_hours())


def local_today():
    return local_now().date()


# ------------------------------------------------------------------- API
class ApiError(Exception):
    pass


def _headers():
    tok = st.session_state.get("token")
    return {"Authorization": f"Bearer {tok}"} if tok else {}


_HTTP = requests.Session()     # giu ket noi toi backend (khoi bat tay TCP lai moi lan goi)


def _call(method, path, raw=False, **kw):
    try:
        r = _HTTP.request(method, f"{API_BASE}{path}", headers=_headers(), timeout=20, **kw)
    except requests.RequestException:
        raise ApiError("Không kết nối được máy chủ. Hãy chạy backend: uvicorn backend.main:app --port 8000")
    if r.status_code == 401 and st.session_state.get("token"):
        st.session_state.clear()
        st.query_params.clear()
        st.rerun()
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except ValueError:
            detail = r.text
        raise ApiError(detail if isinstance(detail, str) else str(detail))
    return r.content if raw else r.json()


def api_get(path, params=None):
    return _call("GET", path, params=params)


def api_get_bytes(path):
    return _call("GET", path, raw=True)


def api_post(path, payload=None, params=None):
    return _call("POST", path, json=payload, params=params)


def api_put(path, payload):
    return _call("PUT", path, json=payload)


def api_delete(path):
    return _call("DELETE", path)


def safe_get(path, params=None):
    try:
        return api_get(path, params)
    except ApiError as e:
        st.error(str(e))
        return None


def _fetch(path, params, headers):
    """Goi GET trong luong phu (khong dung st.*). Tra ve (du lieu, loi, ma HTTP)."""
    try:
        r = _HTTP.get(f"{API_BASE}{path}", params=params, headers=headers, timeout=20)
    except requests.RequestException:
        return None, "Không kết nối được máy chủ. Hãy chạy backend: uvicorn backend.main:app --port 8000", 0
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except ValueError:
            detail = r.text
        return None, detail if isinstance(detail, str) else str(detail), r.status_code
    return r.json(), None, r.status_code


def get_many(*calls):
    """Goi NHIEU API CUNG LUC (song song) thay vi lan luot: voi CSDL online, trang Tong quan
    co 6 lan goi moi 2 giay -> tong thoi gian = lan cham nhat chu khong phai cong don.
    calls: (path, params) ... Tra ve danh sach ket qua theo dung thu tu (None neu loi, da bao loi)."""
    from concurrent.futures import ThreadPoolExecutor
    headers = _headers()
    with ThreadPoolExecutor(max_workers=min(8, len(calls))) as ex:
        res = list(ex.map(lambda c: _fetch(c[0], c[1] if len(c) > 1 else None, headers), calls))
    if any(code == 401 for _, _, code in res) and st.session_state.get("token"):
        st.session_state.clear()
        st.query_params.clear()
        st.rerun()
    err = next((e for _, e, _ in res if e), None)
    if err:
        st.error(err)
    return [d for d, _, _ in res]


@st.cache_data(ttl=30, show_spinner=False, max_entries=200)
def _cached_get(path, params_items):
    return api_get(path, dict(params_items) if params_items else None)


def cached_get(path, params=None):
    """Nhu safe_get nhung NHO ket qua 30 giay (dung chung moi nguoi xem). Dung cho bao cao / thong ke
    theo khoang ngay: doi tab, bam nut khong phai hoi lai CSDL online. Khong dung cho so lieu truc tiep."""
    try:
        return _cached_get(path, tuple(sorted((params or {}).items())))
    except ApiError as e:
        st.error(str(e))
        return None


def api_is_up() -> bool:
    try:
        return requests.get(f"{API_BASE}/health", timeout=2).status_code == 200
    except requests.RequestException:
        return False


# ------------------------------------------------------------------- dang nhap
def current_user():
    return st.session_state.get("user")


def has_role(*roles) -> bool:
    u = current_user()
    return bool(u) and u["role"] in roles


def restore_session() -> bool:
    """Giu dang nhap khi tai lai trang (F5): token nam o tham so ?s= tren URL."""
    if st.session_state.get("token"):
        st.query_params["s"] = st.session_state["token"]
        return True
    tok = st.query_params.get("s")
    if not tok:
        return False
    try:
        r = requests.get(f"{API_BASE}/auth/me", headers={"Authorization": f"Bearer {tok}"}, timeout=5)
    except requests.RequestException:
        return False
    if r.status_code != 200:
        del st.query_params["s"]
        return False
    st.session_state["token"], st.session_state["user"] = tok, r.json()
    return True


BRIDGE_SVG = """<svg viewBox="0 0 360 150" xmlns="http://www.w3.org/2000/svg" fill="none" stroke="#C9A45C" stroke-width="1.4">
<path d="M10 128 H350"/><path d="M40 128 Q180 70 320 128" />
<path d="M70 114 V86 M110 100 V78 M150 92 V72 M210 92 V72 M250 100 V78 M290 114 V86"/>
<path d="M58 88 Q180 40 302 88"/><path d="M52 86 L180 26 L308 86"/>
<path d="M150 40 L180 14 L210 40"/><path d="M174 14 V6 M186 14 V6"/>
<circle cx="120" cy="96" r="3"/><circle cx="240" cy="96" r="3"/>
<path d="M10 140 Q40 134 70 140 T130 140 T190 140 T250 140 T310 140 T350 140" stroke-opacity=".5"/>
</svg>"""


def login_page():
    apply_theme()
    st.markdown("<style>.block-container{max-width:1100px;padding-top:6vh}</style>", unsafe_allow_html=True)
    left, gap, right = st.columns([1.15, .12, 1])
    with left:
        st.markdown(
            f"""<div style="background:#1E1814;color:#EDE4D3;padding:44px 42px 36px;min-height:520px;position:relative">
            <div style="font-size:.7rem;letter-spacing:.3em;color:#C9A45C;font-weight:600">HỘI AN · DI SẢN THẾ GIỚI</div>
            <div style="font-family:var(--serif);font-size:3.1rem;line-height:1.05;margin:18px 0 10px;font-weight:600">Chùa Cầu</div>
            <div style="font-family:var(--serif);font-size:1.35rem;color:#C9B89C;font-style:italic">Lai Viễn Kiều · 1593</div>
            <div style="width:44px;height:1px;background:#C9A45C;margin:26px 0"></div>
            <div style="font-size:.92rem;line-height:1.75;color:#CDBFA8;font-weight:300;max-width:380px">
            Hệ thống camera AI giám sát lượng khách, cảnh báo quá tải và phân tích cơ cấu du khách,
            giúp gìn giữ di tích và an toàn cho người tham quan.</div>
            <div style="margin-top:40px;opacity:.9">{BRIDGE_SVG}</div>
            <div style="position:absolute;bottom:22px;left:42px;font-size:.72rem;color:#8F826F;letter-spacing:.08em">
            SMARTCAU AI · NHÓM 50 · ĐẠI HỌC KINH TẾ ĐÀ NẴNG</div></div>""",
            unsafe_allow_html=True)
    with right:
        st.markdown('<div style="height:70px"></div><div class="sc-eyebrow">Đăng nhập hệ thống</div>'
                    '<div class="sc-title" style="font-size:2.1rem">Trạm quản lý</div>'
                    '<div class="sc-sub">Dành cho người trực, cán bộ quản lý và quản trị viên.</div>'
                    '<div class="sc-rule" style="margin-bottom:22px"><span></span></div>', unsafe_allow_html=True)
        if not api_is_up():
            alert_box("Chưa kết nối được máy chủ.", "warn")
        st.markdown("<style>div[data-testid='stForm']{background:transparent !important;border:none !important;padding:0 !important}"
                    "[data-baseweb='input']{height:46px}</style>", unsafe_allow_html=True)
        with st.form("login", border=False):
            username = st.text_input("Tên đăng nhập")
            password = st.text_input("Mật khẩu", type="password")
            ok = st.form_submit_button("Đăng nhập", type="primary", width="stretch")
        if ok:
            try:
                r = requests.post(f"{API_BASE}/auth/login", json={"username": username, "password": password}, timeout=8)
            except requests.RequestException:
                st.error("Không kết nối được máy chủ.")
                return
            if r.status_code == 200:
                d = r.json()
                st.session_state["token"] = d.pop("token")
                st.session_state["user"] = d
                st.query_params["s"] = st.session_state["token"]
                st.rerun()
            else:
                try:
                    st.error(r.json().get("detail", "Đăng nhập thất bại."))
                except ValueError:
                    st.error("Đăng nhập thất bại.")


def change_password_form(forced=False):
    if forced:
        note("Bạn đang dùng mật khẩu mặc định hoặc mật khẩu tạm do quản trị viên đặt. Hãy đổi mật khẩu để tiếp tục.")
    with st.form("change_pw", clear_on_submit=True):
        old = st.text_input("Mật khẩu hiện tại", type="password")
        new = st.text_input("Mật khẩu mới (ít nhất 6 ký tự)", type="password")
        new2 = st.text_input("Nhập lại mật khẩu mới", type="password")
        ok = st.form_submit_button("Đổi mật khẩu", type="primary")
    if ok:
        if new != new2:
            st.error("Hai lần nhập mật khẩu mới không khớp.")
            return
        try:
            api_post("/auth/change_password", {"old_password": old, "new_password": new})
            st.session_state["user"]["must_change_password"] = False
            st.success("Đã đổi mật khẩu.")
            st.rerun()
        except ApiError as e:
            st.error(str(e))


def logout():
    try:
        api_post("/auth/logout")
    except ApiError:
        pass
    st.session_state.clear()
    st.query_params.clear()
    st.rerun()


# ------------------------------------------------------------- so do cau truc quan
LEVEL_COLOR = {"OK": C["ok"], "WARNING": C["warn"], "ALERT": C["warn"], "CRITICAL": C["danger"]}


def bridge_svg(count: int, cap: int, level: str = "OK", in_rate=None, out_rate=None) -> str:
    """So do Chua Cau: moi cham = 1 nguoi dang tren cau, mau theo muc canh bao."""
    col = LEVEL_COLOR.get(level, C["ok"])
    n = max(0, int(count))
    slots = max(cap, n)
    dots = []
    for i in range(min(n, 60)):
        t = (i + 0.5) / max(slots, 1)
        x = 110 + t * 380
        y = 150 - 46 * (1 - (2 * t - 1) ** 2) - (10 if i % 2 else 0)
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{col}" opacity=".92"><animate attributeName="r" '
                    f'values="6;6.6;6" dur="{2 + (i % 5) * .3:.1f}s" repeatCount="indefinite"/></circle>')
    pct = min(100, round(n / cap * 100)) if cap else 0
    rate_in = "" if in_rate is None else f"vào {str(in_rate).replace('.', ',')}/phút"
    rate_out = "" if out_rate is None else f"ra {str(out_rate).replace('.', ',')}/phút"
    return f"""
<svg viewBox="0 0 600 246" width="100%" xmlns="http://www.w3.org/2000/svg" style="display:block">
  <defs><linearGradient id="w" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#C9D8D5"/><stop offset="1" stop-color="#EEF2EF"/></linearGradient></defs>
  <rect x="0" y="182" width="600" height="48" fill="url(#w)" opacity=".55"/>
  <path d="M0 196 Q50 190 100 196 T200 196 T300 196 T400 196 T500 196 T600 196" stroke="#9FB6B2" fill="none" stroke-width="1"/>
  <path d="M60 172 Q300 70 540 172" stroke="{C['wood']}" stroke-width="7" fill="none" stroke-linecap="round"/>
  <path d="M60 182 Q300 92 540 182" stroke="{C['wood']}" stroke-width="2" fill="none" opacity=".5"/>
  <path d="M96 118 L300 40 L504 118" stroke="{C['oxblood']}" stroke-width="3" fill="none" stroke-linejoin="round"/>
  <path d="M260 56 L300 26 L340 56" stroke="{C['oxblood']}" stroke-width="3" fill="none"/>
  <path d="M120 112 V150 M200 84 V128 M300 62 V112 M400 84 V128 M480 112 V150" stroke="{C['wood']}" stroke-width="2" opacity=".55"/>
  {''.join(dots)}
  <text x="22" y="200" font-family="Be Vietnam Pro" font-size="12" fill="{C['muted']}">CHÂN CẦU 1</text>
  <text x="578" y="200" text-anchor="end" font-family="Be Vietnam Pro" font-size="12" fill="{C['muted']}">CHÂN CẦU 2</text>
  <text x="22" y="218" font-family="Be Vietnam Pro" font-size="12" fill="{C['teal']}">{rate_in}</text>
  <text x="578" y="218" text-anchor="end" font-family="Be Vietnam Pro" font-size="12" fill="{C['teal']}">{rate_out}</text>
  <text x="300" y="238" text-anchor="middle" font-family="Cormorant Garamond, serif" font-size="22" font-weight="600" fill="{col}">{n} / {cap} người · {pct}%</text>
</svg>"""


TONE_MARK = {"up": ("▲", C["ok"]), "down": ("▼", C["danger"]), "warn": ("!", C["warn"]), "info": ("i", C["teal"])}


def insight_list(items):
    rows = []
    for it in items:
        mark, col = TONE_MARK.get(it["tone"], TONE_MARK["info"])
        rows.append(f'<div style="display:flex;gap:12px;padding:10px 0;border-bottom:1px solid var(--line)">'
                    f'<div style="flex:0 0 22px;height:22px;border:1px solid {col};color:{col};font-size:.7rem;font-weight:700;'
                    f'display:flex;align-items:center;justify-content:center;margin-top:2px">{mark}</div>'
                    f'<div><div style="font-weight:600;font-size:.9rem">{it["title"]}</div>'
                    f'<div style="color:#5F554B;font-size:.88rem;line-height:1.55">{it["text"]}</div></div></div>')
    st.markdown("".join(rows), unsafe_allow_html=True)


def alert_watcher():
    """Thong bao noi (toast) o MOI trang khi co su co Do moi, doan khach lon, mat tin hieu camera."""
    @st.fragment(run_every=5)
    def _watch():
        try:
            incidents = api_get("/incidents", {"status": "open"})
            events = api_get("/system_events", {"limit": 15})
        except ApiError:
            return
        seen = st.session_state.setdefault("_seen_alerts", None)
        current = {f"i{i['id']}" for i in incidents} | {f"e{e['id']}" for e in events}
        if seen is None:                      # lan dau mo trang: chi ghi nho, khong bao lai chuyen cu
            st.session_state["_seen_alerts"] = current
        else:
            for i in incidents:
                if f"i{i['id']}" not in seen:
                    st.toast(f"**Cảnh báo Đỏ · sự cố #{i['id']}** — {i['peak_count']} người trên cầu. "
                             "Mở trang Trực ca để xác nhận.", icon=":material/warning:")
            for e in events:
                if f"e{e['id']}" not in seen and e["event_type"] in ("GROUP_DETECTED", "CAMERA_LOST", "WARNING"):
                    st.toast(f"**{e['label']}** — {(e['message'] or '').replace('[SmartCau AI] ', '')[:110]}",
                             icon=":material/groups:" if e["event_type"] == "GROUP_DETECTED" else ":material/notifications:")
            st.session_state["_seen_alerts"] = seen | current
        try:   # vach mau tren dau moi trang: cung mau voi muc canh bao o Tong quan, Truc ca, bang LED
            lvl = api_get("/display/state").get("level", "OK")
        except ApiError:
            lvl = "OK"
        stripe = {"WARNING": C["warn"], "ALERT": C["warn"], "CRITICAL": C["danger"]}.get(lvl, "transparent")
        st.markdown(f"<style>:root{{--sc-level:{stripe}}}</style>", unsafe_allow_html=True)
        if incidents:
            st.markdown(f'<div style="margin-top:10px;padding:8px 10px;border:1px solid #8E2418;background:rgba(142,36,24,.25);'
                        f'color:#F3D9D3;font-size:.8rem">● {len(incidents)} sự cố đang mở</div>', unsafe_allow_html=True)
    _watch()
