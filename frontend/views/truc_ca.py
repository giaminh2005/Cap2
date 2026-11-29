"""
frontend/views/truc_ca.py  —  MODULE M3 · F2.4 Ghi nhan xu ly su co (FR-07, AC-04.1, AC-04.2, KPI O4, O5)
Phu trach: HOAN.
Xac nhan "Da xu ly" bang 1 cham; danh dau "Bao sai" de tinh ty le canh bao sai (O5).
Su co tu dong khi <= 15 nguoi lien tuc 15 giay. Tu cap nhat 2 giay.
"""

from datetime import datetime

import pandas as pd
import streamlit as st

from common import (C, ApiError, api_post, badge, empty, empty_state, flash, fmt_duration, fmt_int, fmt_mmss, fmt_pct,
                    fmt_time, kpi, kpi_row, page_header, safe_get, section, show_flash, tone_style)

page_header("Vận hành · Người trực kiểm soát vé", "Trực ca & sự cố",
            "Xác nhận đã xử lý sự cố quá tải chỉ với một chạm. Đánh dấu “báo sai” nếu cảnh báo không đúng thực tế.")


RECENT_CLOSED_SEC = 600      # su co vua dong trong 10 phut: van hien the day du 3 moc tren cung


def _act(path, payload=None, done=""):
    try:
        api_post(path, payload)
        if done:
            flash(done)
        st.rerun(scope="fragment")
    except ApiError as e:
        st.error(str(e))


def _mmss(sec) -> str:
    sec = int(sec or 0)
    return f"{sec // 60:02d}:{sec % 60:02d}"


def _age(iso_utc) -> float:
    return (datetime.utcnow() - datetime.fromisoformat(str(iso_utc).replace("Z", ""))).total_seconds()


def timeline(i) -> str:
    """Ba moc Phat hien -> Xac nhan -> Dong; moc dang cho nhap nhay."""
    hm = "%H:%M:%S"
    if i["acknowledged"]:
        ack = ("done", f'{fmt_time(i["acked_at"], hm)}<br>{i["acked_by"]}')
    elif i["status"] == "closed":
        ack = ("", "không có")
    else:
        ack = ("now", f"chờ người trực · {_mmss(i['duration_seconds'])}")
    if i["status"] == "closed":
        how = "tự động" if i["close_reason"] == "auto" else f"thủ công · {i['closed_by']}"
        close = ("done", f'{fmt_time(i["closed_at"], hm)}<br>{how}')
    else:
        close = ("", "tự đóng khi cầu hết quá tải")
    steps = [("done", "Phát hiện", fmt_time(i["opened_at"], hm)), (ack[0], "Xác nhận", ack[1]),
             (close[0], "Đóng", close[1])]
    return '<div class="sc-steps">' + "".join(
        f'<div class="sc-step {c}"><b>{t}</b>{v}</div>' for c, t, v in steps) + "</div>"


def acked_line(i) -> str:
    return (f'<div class="sc-acked"><b>{i["acked_by"]}</b> đã xác nhận lúc <b>{fmt_time(i["acked_at"], "%H:%M:%S")}</b>'
            f' · Phản hồi sau {fmt_duration(i["handle_seconds"])}</div>')


def incident_card(i):
    is_open = i["status"] == "open"
    color = C["danger"] if is_open and not i["acknowledged"] else C["ok"] if i["acknowledged"] else C["stone"]
    tone_cls, tone_css = tone_style(f"inc{i['id']}", color)
    new = " new" if is_open and not i["acknowledged"] and (i["duration_seconds"] or 0) < 12 else ""
    if is_open:
        eyebrow = f"Cảnh báo Đỏ · sự cố #{i['id']}"
        sub = (f"Bắt đầu {fmt_time(i['opened_at'], '%H:%M:%S')} · đã kéo dài {fmt_duration(i['duration_seconds'])}"
               f" · {i['alert_count']} lần cảnh báo")
    else:
        eyebrow = f"Đã đóng · sự cố #{i['id']}"
        sub = f"Kéo dài {fmt_duration(i['duration_seconds'])} · {i['alert_count']} lần cảnh báo"
    state = (acked_line(i) if i["acknowledged"] else
             f'<span class="sc-timer">Chưa xử lý · {_mmss(i["duration_seconds"])}</span>' if is_open else "")
    if i["false_alarm"]:
        state += "&nbsp;" + badge(f"Báo sai · {i['false_by']}", "warn")
    return (f'<div class="sc-inc {tone_cls}{new}" style="{tone_css}">'
            f'<div class="sc-eyebrow" style="color:{"var(--danger)" if is_open else "var(--muted)"}">{eyebrow}</div>'
            f'<div class="sc-title" style="font-size:1.9rem;margin:2px 0 4px">{i["peak_count"]} người trên cầu</div>'
            f'<div class="sc-sub">{sub}</div><div style="margin-top:10px">{state}</div>{timeline(i)}</div>')


@st.fragment(run_every=2)
def open_incidents():
    show_flash()
    section("Sự cố đang mở")
    incidents = safe_get("/incidents", {"status": "open"})
    if incidents is None:
        return
    if not incidents:
        empty_state("Không có sự cố quá tải nào đang mở",
                    "Khi cầu vượt sức chứa liên tục 15 giây, thẻ sự cố sẽ hiện ở đây kèm nút Đã xử lý. "
                    "Trang tự cập nhật mỗi 2 giây.")
    for i in incidents:
        with st.container(border=True):
            c1, c2 = st.columns([3.2, 1.2], gap="medium")
            c1.markdown(incident_card(i), unsafe_allow_html=True)
            with c2:
                note_txt = st.text_input("Ghi chú", key=f"note{i['id']}", placeholder="vd: đã dừng đoàn tại đầu cầu Bắc")
                if not i["acknowledged"] and st.button("Đã xử lý", key=f"ack{i['id']}", type="primary", width="stretch",
                                                       icon=":material/task_alt:",
                                                       help="Ghi nhận bạn đã tiếp nhận và ra điều tiết. Sự cố vẫn mở."):
                    _act(f"/incidents/{i['id']}/ack", {"note": note_txt},
                         f"Đã xác nhận sự cố #{i['id']} · phản hồi sau {fmt_duration(i['duration_seconds'])}")
                if not i["false_alarm"] and st.button("Báo sai", key=f"fa{i['id']}", width="stretch",
                                                      help="Cảnh báo không đúng thực tế"):
                    _act(f"/incidents/{i['id']}/false_alarm", {"is_false": True, "note": note_txt},
                         f"Đã đánh dấu sự cố #{i['id']} là báo sai")
                ck = f"confirm_close{i['id']}"
                if not st.session_state.get(ck):
                    if st.button("Đóng sự cố", key=f"close{i['id']}", width="stretch",
                                 help="Kết thúc sự cố. Dùng khi camera mất tín hiệu và đã xử lý xong bằng tay"):
                        st.session_state[ck] = True
                        st.rerun(scope="fragment")
                else:
                    st.markdown(f'<div class="sc-confirm">Đóng sự cố #{i["id"]}? Sự cố sẽ <b>kết thúc ngay</b>'
                                f'{"" if i["acknowledged"] else ", kể cả khi chưa ai xác nhận"}.</div>',
                                unsafe_allow_html=True)
                    y, n = st.columns(2)
                    if y.button("Đóng", key=f"closeyes{i['id']}", type="primary", width="stretch"):
                        st.session_state.pop(ck, None)
                        _act(f"/incidents/{i['id']}/close", done=f"Đã đóng sự cố #{i['id']}")
                    if n.button("Hủy", key=f"closeno{i['id']}", width="stretch"):
                        st.session_state.pop(ck, None)
                        st.rerun(scope="fragment")

    recent = [i for i in (safe_get("/incidents", {"status": "closed", "limit": 3}) or [])
              if i["closed_at"] and _age(i["closed_at"]) <= RECENT_CLOSED_SEC]
    if recent:
        section("Vừa kết thúc", "10 phút gần nhất")
        for i in recent:
            with st.container(border=True):
                st.markdown(incident_card(i), unsafe_allow_html=True)


open_incidents()

tab1, tab2 = st.tabs(["Sự cố đã đóng", "Nhật ký cảnh báo"])
with tab1:
    closed = safe_get("/incidents", {"status": "closed", "limit": 200}) or []
    real = [i for i in closed if not i["false_alarm"]]
    within = [i for i in real if i["handle_seconds"] is not None and i["handle_seconds"] <= 180]
    handled = [i["handle_seconds"] for i in real if i["handle_seconds"] is not None]
    kpi_row([
        kpi("Sự cố đã đóng", fmt_int(len(closed)), "200 sự cố gần nhất", "primary"),
        kpi("Xử lý trong 3 phút", fmt_pct(len(within) / len(real) * 100) if real else "–", "mục tiêu ≥ 90%",
            "ok" if real and len(within) / len(real) >= .9 else "warn"),
        kpi("Phản hồi trung bình", fmt_mmss(sum(handled) / len(handled)) if handled else "–", "từ lúc báo Đỏ đến lúc xác nhận", "info"),
        kpi("Báo sai", fmt_pct((len(closed) - len(real)) / len(closed) * 100) if closed else "–", "mục tiêu ≤ 5%",
            "ok" if closed and (len(closed) - len(real)) / len(closed) <= .05 else "warn"),
    ])
    if closed:
        st.dataframe(pd.DataFrame([{
            "Mã": str(i["id"]), "Bắt đầu": fmt_time(i["opened_at"]), "Kết thúc": fmt_time(i["closed_at"]),
            "Kéo dài": fmt_duration(i["duration_seconds"]), "Cao nhất": str(i["peak_count"]),
            "Người xác nhận": i["acked_by"] or "–", "Phản hồi sau": fmt_duration(i["handle_seconds"]),
            "Cách đóng": "Tự động" if i["close_reason"] == "auto" else f"Thủ công · {i['closed_by']}",
            "Báo sai": "Có" if i["false_alarm"] else "", "Ghi chú": i["false_note"] or i["note"] or "",
        } for i in closed]), width="stretch", hide_index=True, height=360)
        with st.expander("Đánh dấu / bỏ đánh dấu báo sai cho sự cố đã đóng"):
            c1, c2, c3 = st.columns([1, 2, 1])
            iid = c1.selectbox("Sự cố", [i["id"] for i in closed], format_func=lambda x: f"#{x}")
            why = c2.text_input("Lý do", placeholder="vd: camera đếm nhầm bóng người")
            cur = next(i for i in closed if i["id"] == iid)
            if c3.button("Bỏ đánh dấu" if cur["false_alarm"] else "Đánh dấu báo sai", width="stretch"):
                try:
                    api_post(f"/incidents/{iid}/false_alarm", {"is_false": not cur["false_alarm"], "note": why})
                    flash(f"Đã bỏ đánh dấu báo sai cho sự cố #{iid}" if cur["false_alarm"]
                          else f"Đã đánh dấu sự cố #{iid} là báo sai")
                    st.rerun()
                except ApiError as e:
                    st.error(str(e))
    else:
        empty_state("Chưa có sự cố nào được đóng",
                    "Sự cố tự đóng khi cầu hết quá tải, hoặc người trực bấm Đóng sự cố. Các chỉ số phản hồi sẽ tính từ đây.")

with tab2:
    events = safe_get("/system_events", {"limit": 200}) or []
    if events:
        st.dataframe(pd.DataFrame([{
            "Thời gian": fmt_time(e["timestamp"]), "Loại": e["label"], "Camera": str(e["camera_id"] or "–"),
            "Số người": str(e["count"]) if e["count"] is not None else "–",
            "Nội dung": (e["message"] or "").replace("[SmartCau AI] ", ""),
        } for e in events]), width="stretch", hide_index=True, height=460)
    else:
        empty_state("Chưa có cảnh báo nào",
                    "Nhật ký ghi mọi cảnh báo Vàng, Đỏ, đoàn khách lớn và mất tín hiệu camera do hai camera chân cầu gửi về.")
