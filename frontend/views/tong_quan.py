"""
frontend/views/tong_quan.py  —  MODULE M6 · F5.1 Dashboard truc tiep (FR-10, AC-06.1, NFR-01, FR-17)
Phu trach: KHANH.
So do cau truc tiep, muc canh bao, xu huong 5 phut, du kien bao lau day cau,
thoi gian cho (FR-17), dien bien 60 phut, du bao luot vao trong ngay, nhan dinh
tu dong, su co dang mo, trang thai camera. Phan truc tiep tu cap nhat 2 giay.
"""

import pandas as pd
import streamlit as st

from common import (C, GENDER_VI, HAS_PLOTLY, STATUS_META, alert_box, badge, bridge_svg, count_up, empty, fmt_duration,
                    fmt_int, fmt_time, insight_list, kpi, kpi_row, get_many, page_header, pop_class, section,
                    skeleton, status_badge, style_fig, to_local, tone_style, width_style)

if HAS_PLOTLY:
    import plotly.graph_objects as go

page_header("Vận hành · Thời gian thực", "Tổng quan",
            "Tình hình Chùa Cầu lúc này, xu hướng vài phút tới và dự báo trong ngày. Phần trực tiếp tự cập nhật mỗi 2 giây.")


def _mmss(sec) -> str:
    sec = int(sec or 0)
    return f"{sec // 60:02d}:{sec % 60:02d}"


TONE_COLOR = {"ok": C["ok"], "warn": C["warn"], "danger": C["danger"]}


def guidance(status, count, maximum, warn_at, lv):
    """Cau huong dan cho nguoi truc, doi theo muc canh bao: (cau chinh, phan nhan manh, dong phu)."""
    room = max(0, maximum - count)
    if status == "CRITICAL":
        return ("Quá tải", "Tạm dừng cho khách lên cầu",
                f"Vượt sức chứa {maximum} người. Xác nhận xử lý ở trang Trực ca & sự cố."
                + (f" Thời gian chờ dự kiến {lv['wait_label']}." if lv["wait_label"] else ""))
    if status in ("WARNING", "ALERT"):
        return ("Cầu sắp đầy", "Nhắc khách đi chậm",
                f"Không dừng lại trên cầu. Còn {room} chỗ trước sức chứa {maximum}.")
    if lv["minutes_to_full"] is not None and lv["minutes_to_full"] <= 5:
        return ("Sắp đông", "Cân nhắc điều tiết sớm",
                f"Với tốc độ hiện tại, cầu chạm sức chứa sau khoảng {lv['minutes_to_full']:.0f} phút.")
    return ("Cầu thông thoáng", "Khách lên cầu bình thường", f"Còn {room} chỗ · cảnh báo Vàng từ {warn_at} người.")


def hero(cur, cfg, lv):
    """So do cau + so nguoi + thanh suc chua + cau huong dan trong CUNG mot khoi, mau theo muc canh bao."""
    count, maximum, warn_at = cur["current_count"], cfg["alert_threshold"], cfg["warning_threshold"]
    status = cur["current_status"]
    tone = STATUS_META.get(status, STATUS_META["OK"])["tone"]
    tone_cls, tone_css = tone_style("tq_tone", TONE_COLOR.get(tone, C["ok"]))
    scale = max(maximum * 1.2, count, 1)
    w_ph, w_css = width_style("tq_w", min(100.0, count / scale * 100))
    head, strong, hint = guidance(status, count, maximum, warn_at, lv)
    trend = badge(f"Xu hướng 5 phút: {lv['trend']} ({lv['net_per_min']:+.1f}/phút)".replace(".", ","),
                  "warn" if lv["trend"] == "tăng" else "ok" if lv["trend"] == "giảm" else "muted")
    st.markdown(
        f'<div class="sc-hero {tone_cls}" style="{tone_css}">'
        f'<div class="viz"><div class="sc-eyebrow">Trên cầu lúc này</div>'
        f'{bridge_svg(count, maximum, status, lv["in_per_min"], lv["out_per_min"])}</div>'
        f'<div><div class="sc-eyebrow" style="margin-top:6px">Số người trên cầu</div>'
        f'<div style="margin-top:8px"><span class="num {pop_class("tq_pop", count)}">{count_up("tq_count", count)}</span>'
        f'<span class="cap">/ {maximum} người</span></div>'
        f'<div class="sc-gauge"><div class="fill {w_ph}" style="{w_css}"></div>'
        f'<div class="mark" style="left:{warn_at / scale * 100:.1f}%"><i>Vàng {warn_at}</i></div>'
        f'<div class="mark" style="left:{maximum / scale * 100:.1f}%"><i>Sức chứa {maximum}</i></div></div>'
        f'<div class="guide">{head} · <span>{strong}</span></div><div class="hint">{hint}</div>'
        f'<div class="badges">{status_badge(status)}{trend}</div></div></div>',
        unsafe_allow_html=True)


@st.fragment(run_every=2)
def live():
    ph = st.empty()
    if not st.session_state.get("_tq_loaded"):          # lan dau: khung cho thay cho man hinh trong
        ph.markdown(skeleton((("100%", 300), ("100%", 96))), unsafe_allow_html=True)
    cur, cfg, lv, hist, incidents, cams = get_many(
        ("/stats/current",), ("/config",), ("/insights/live",), ("/stats/occupancy/history", {"minutes": 60}),
        ("/incidents", {"status": "open"}), ("/bridge/cameras",))
    ph.empty()
    if cur is None or cfg is None or lv is None:
        return
    st.session_state["_tq_loaded"] = True
    maximum = cfg["alert_threshold"]

    if not cfg["is_open_now"]:
        alert_box(f"Ngoài giờ hoạt động ({cfg['open_time']}–{cfg['close_time']}). Cảnh báo Vàng tạm không gửi tin nhắn.", "info")
    hero(cur, cfg, lv)
    # Do tuoi so lieu: nguoi truc can biet so dang nhin la so moi hay so cu
    if cur["status_stale"]:
        last = fmt_time(cur["last_update"], "%H:%M:%S") if cur["last_update"] else None
        st.markdown(f'<div class="sc-stale">Dữ liệu chưa cập nhật · '
                    f'{"Lần cuối " + last if last else "chưa nhận được số liệu từ camera chân cầu 1"}</div>',
                    unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="sc-fresh">Số liệu trực tiếp · cập nhật {fmt_time(cur["last_update"], "%H:%M:%S")}</div>',
                    unsafe_allow_html=True)

    to_full = lv["minutes_to_full"]
    kpi_row([
        kpi("Đầy cầu sau", "–" if to_full is None else f"{to_full:.0f}<small> phút</small>",
            "nếu giữ tốc độ hiện tại" if to_full is not None else "khách không tăng",
            "warn" if to_full is not None and to_full <= 10 else ""),
        kpi("Thời gian chờ", lv["wait_label"] or "Không chờ", "khi cầu đầy", "danger" if lv["wait_label"] else "ok"),
        kpi("Sự cố đang mở", count_up("tq_open", cur["open_incidents"] or 0, start_from_zero=False),
            "cần xác nhận xử lý" if cur["open_incidents"] else "không có sự cố",
            "danger" if cur["open_incidents"] else "ok"),
    ])
    kpi_row([
        kpi("Lượt vào cầu hôm nay", count_up("tq_entries", cur["entries_today"] or 0),
            f"{'+' if (lv['today_vs_usual'] or 1) >= 1 else ''}{round(((lv['today_vs_usual'] or 1) - 1) * 100)}% so với ngày thường"
            if lv["today_vs_usual"] else "hai camera chân cầu", "primary"),
        kpi("Dự kiến cả ngày", fmt_int((cur["entries_today"] or 0) + (lv["expected_rest_of_day"] or 0))
            if lv["expected_rest_of_day"] is not None else "–",
            f"cao điểm còn lại {lv['expected_peak']['hour']}h" if lv["expected_peak"] else "cần ≥ 1 tuần dữ liệu", "info"),
        kpi("Lượt qua mặt tiền", fmt_int(cur["facade_today"]), "đi ngang, không lên cầu", "info"),
    ])

    c1, c2 = st.columns([2.1, 1], gap="large")
    with c1:
        section("Diễn biến số người trên cầu", "60 phút gần nhất")
        hist = hist or []
        if not hist:
            empty("Chưa có dữ liệu. Biểu đồ sẽ hiện khi camera chân cầu 1 hoạt động.")
        elif HAS_PLOTLY:
            df = pd.DataFrame(hist)
            df["time"] = df["timestamp"].map(to_local)
            fig = go.Figure(go.Scatter(x=df["time"], y=df["count"], mode="lines", line=dict(color=C["oxblood"], width=1.8),
                                       fill="tozeroy", fillcolor="rgba(125,35,24,.07)", name="Số người",
                                       hovertemplate="%{x|%H:%M:%S} · %{y} người<extra></extra>"))
            fig.add_hline(y=maximum, line=dict(color=C["danger"], dash="dash", width=1), annotation_position="top left",
                          annotation_text=f"Sức chứa {maximum}", annotation_font_color=C["danger"])
            fig.add_hline(y=cfg["warning_threshold"], line=dict(color=C["gold"], dash="dot", width=1),
                          annotation_position="bottom left", annotation_text=f"Vàng {cfg['warning_threshold']}",
                          annotation_font_color=C["gold"])
            fig.update_xaxes(tickformat="%H:%M")
            st.plotly_chart(style_fig(fig, 280, legend=False), width="stretch", key="occ")
    with c2:
        section("Sự cố đang mở")
        incidents = incidents or []
        if not incidents:
            empty("Không có sự cố.")
        for i in incidents:
            state = (f'<span class="sc-badge ok">{i["acked_by"]} đã xác nhận · sau {fmt_duration(i["handle_seconds"])}</span>'
                     if i["acknowledged"] else
                     f'<span class="sc-timer">Chưa xử lý · {_mmss(i["duration_seconds"])}</span>')
            st.markdown(f'<div class="sc-item danger"><div class="t">Sự cố #{i["id"]} · cao nhất {i["peak_count"]} người</div>'
                        f'<div class="m" style="margin-bottom:6px">Từ {fmt_time(i["opened_at"], "%H:%M:%S")} · '
                        f'{fmt_duration(i["duration_seconds"])}</div>{state}</div>', unsafe_allow_html=True)
        section("Camera chân cầu")
        for c in cams or []:
            st.markdown(f'<div class="sc-item"><div class="t">Camera {c["camera_id"]}</div><div class="m">' +
                        (badge(f"Hoạt động · {c['fps']} khung/giây", "ok") if c["online"] else badge("Mất tín hiệu", "danger"))
                        + "</div></div>", unsafe_allow_html=True)
        g = cur.get("gender_today") or {}
        if g:
            st.markdown('<div class="sc-eyebrow" style="margin-top:14px">Khách vào hôm nay</div>' +
                        " ".join(badge(f"{GENDER_VI.get(k, k)} {v}", "muted") for k, v in g.items()), unsafe_allow_html=True)


live()


@st.fragment(run_every=60)
def outlook():
    lv, ins = get_many(("/insights/live",), ("/insights/summary",))
    if lv is None or ins is None:
        return
    c1, c2 = st.columns([2.1, 1], gap="large")
    with c1:
        sub = "thực tế, ngày thường, tuần trước và dự báo"
        if lv.get("vs_last_week_pct") is not None:
            sub += f" · {lv['vs_last_week_pct']:+d}% so với cùng giờ tuần trước"
        section("Lượt vào theo giờ hôm nay", sub)
        if not lv["forecast"]:
            empty("Cần ít nhất một tuần dữ liệu cùng thứ để dự báo.")
        elif HAS_PLOTLY:
            f = pd.DataFrame(lv["forecast"])
            f = f[(f["hour"] >= 6) & (f["hour"] <= 23)]
            now_h = int(lv["now"][11:13])
            fut = f[f["hour"] >= now_h]
            fig = go.Figure()
            fig.add_bar(x=f["hour"], y=f["actual"], name="Hôm nay", marker_color=C["oxblood"],
                        hovertemplate="%{x}h · %{y} lượt<extra>Hôm nay</extra>")
            fig.add_scatter(x=f["hour"], y=f["usual"], name=f"Trung bình {lv['history_days']} tuần, cùng thứ",
                            mode="lines", line=dict(color=C["stone"], width=1.5, dash="dot"),
                            hovertemplate="%{x}h · %{y} lượt<extra>Ngày thường</extra>")
            if f["last_week"].notna().any():
                fig.add_scatter(x=f["hour"], y=f["last_week"], name="Cùng thứ tuần trước", mode="lines",
                                line=dict(color=C["teal"], width=1.5),
                                hovertemplate="%{x}h · %{y} lượt<extra>Tuần trước</extra>")
            fig.add_scatter(x=fut["hour"], y=fut["expected"], name="Dự báo", mode="lines+markers",
                            line=dict(color=C["gold"], width=2), marker=dict(size=5),
                            hovertemplate="%{x}h · khoảng %{y} lượt<extra>Dự báo</extra>")
            if 6 <= now_h <= 23:
                fig.add_vline(x=now_h - 0.5 + int(lv["now"][14:16]) / 60, line=dict(color=C["muted"], width=1, dash="dash"),
                              annotation_text="bây giờ", annotation_font_color=C["muted"])
            fig.update_xaxes(dtick=1, ticksuffix="h")
            st.plotly_chart(style_fig(fig, 300), width="stretch", key="fc")
    with c2:
        section("Nhận định tự động")
        insight_list(ins["items"])


outlook()
