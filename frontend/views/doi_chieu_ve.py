"""
frontend/views/doi_chieu_ve.py  —  MODULE M5 · F4.1, F4.2 (FR-14, BRULE-08)
Phu trach: HOAN.
Nhap so cuong ve thu tai Chua Cau (theo ngay hoac theo gio, nhap tay hoac
tu tep CSV/Excel) va so voi luot vao long cau do 2 camera dem.
"""

import io
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from common import (COLORS, HAS_PLOTLY, ApiError, api_delete, api_post, empty_state, flash, fmt_int, fmt_time, kpi,
                    kpi_row, local_now, local_today, page_header, safe_get, style_fig)

if HAS_PLOTLY:
    import plotly.graph_objects as go

page_header("Vận hành · Bộ phận soát vé", "Đối chiếu vé", "So sánh số cuống vé thu tại Chùa Cầu với lượt vào lòng cầu do camera đếm.")

day = st.date_input("Ngày đối chiếu", value=local_today(), max_value=local_today(), format="DD/MM/YYYY")
day_s = day.isoformat()

cfg = safe_get("/config") or {}
open_h = int((cfg.get("open_time") or "07:00")[:2])
close_h = int((cfg.get("close_time") or "21:30")[:2])
OPEN_HOURS = list(range(open_h, close_h + 1)) or list(range(24))
existing = {t["hour"]: t["ticket_count"] for t in (safe_get("/tickets", {"date_from": day_s, "date_to": day_s}) or [])}

left, right = st.columns([1, 1])
with left, st.container(border=True):
    st.markdown('<div class="sc-eyebrow" style="margin-bottom:6px">Nhập số cuống vé</div>', unsafe_allow_html=True)
    # Radio nam NGOAI form -> doi lua chon la giao dien doi ngay (o gio chi hien khi nhap tung gio)
    mode = st.segmented_control("Nhập theo", ["Cả ngày", "Từng giờ"], default="Cả ngày", key="tk_mode")
    hour = None
    if mode == "Từng giờ":
        hour = st.selectbox("Khung giờ", OPEN_HOURS, format_func=lambda h: f"{h:02d}:00 – {h + 1:02d}:00"
                            + (f"  ·  đã nhập {existing[h]} vé" if h in existing else ""),
                            index=min(max(0, local_now().hour - OPEN_HOURS[0]), len(OPEN_HOURS) - 1)
                            if day == local_today() else 0)
    cur = existing.get(hour)
    # Khong dat min_value: neu dat 0 thi o nhap chi to do khi go so am va nut Luu lang le luu so cu,
    # nguoi dung khong biet. De nhap tu do roi kiem tra ro rang ben duoi.
    count = st.number_input("Số cuống vé", value=int(cur or 0), max_value=100000, step=10, key=f"tk_count_{day_s}_{hour}")
    if cur is not None:
        st.caption(f"Đã nhập {fmt_int(cur)} vé cho {'cả ngày' if hour is None else f'khung {hour:02d}h'}; lưu lại sẽ ghi đè.")
    if st.button("Lưu", type="primary"):
        if count < 0:
            st.error("Số vé không được âm.")
            st.stop()
        try:
            api_post("/tickets", {"date": day_s, "hour": hour, "ticket_count": int(count)})
            where = "cả ngày" if hour is None else f"khung {hour:02d}:00"
            flash(f"Đã lưu {fmt_int(count)} vé cho {where}" + (f" (thay {fmt_int(cur)} vé)" if cur is not None and cur != count else ""))
            st.rerun()
        except ApiError as e:
            st.error(str(e))


def template_df(kind: str) -> pd.DataFrame:
    """Tep mau: ca ngay = 1 dong; tung gio = moi gio mo cua 1 dong. Cot ticket_count de trong de dien."""
    if kind == "day":
        return pd.DataFrame({"date": [day_s], "hour": [None], "ticket_count": [None]})
    return pd.DataFrame({"date": [day_s] * len(OPEN_HOURS), "hour": OPEN_HOURS, "ticket_count": [None] * len(OPEN_HOURS)})


def to_xlsx(df: pd.DataFrame) -> bytes:
    import io
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        df.to_excel(w, index=False, sheet_name="so_cuong_ve")
        ws = w.sheets["so_cuong_ve"]
        for col, width in (("A", 14), ("B", 8), ("C", 14)):
            ws.column_dimensions[col].width = width
    return buf.getvalue()


def parse_upload(raw: pd.DataFrame):
    """Doc tep so ve, chi ro tung dong loi (so dong tinh nhu trong Excel: dong 1 la tieu de)."""
    df = raw.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = [c for c in ("date", "ticket_count") if c not in df.columns]
    if missing:
        return [], [f"Thiếu cột {', '.join(missing)}. Tệp cần các cột date, hour, ticket_count (tải tệp mẫu ở trên)."]
    items, problems, seen = [], [], {}
    for idx, r in df.iterrows():
        line = int(idx) + 2
        tc = r["ticket_count"]
        if pd.isna(tc):
            continue
        d = str(r["date"])[:10]
        try:
            d = date.fromisoformat(d).isoformat()
        except ValueError:
            problems.append(f"Dòng {line}: ngày “{r['date']}” không đúng dạng YYYY-MM-DD")
            continue
        h = r.get("hour") if "hour" in df.columns else None
        if h is not None and not pd.isna(h):
            try:
                h = int(float(h))
            except (TypeError, ValueError):
                problems.append(f"Dòng {line}: giờ “{h}” không phải số")
                continue
            if not 0 <= h <= 23:
                problems.append(f"Dòng {line}: giờ {h} phải từ 0 đến 23")
                continue
        else:
            h = None
        try:
            v = float(tc)
        except (TypeError, ValueError):
            problems.append(f"Dòng {line}: số vé “{tc}” không phải số")
            continue
        if v < 0:
            problems.append(f"Dòng {line} có số vé âm ({fmt_int(v)})")
            continue
        if not float(v).is_integer():
            problems.append(f"Dòng {line}: số vé {v} không phải số nguyên")
            continue
        key = (d, h)
        if key in seen:
            problems.append(f"Dòng {line} trùng ngày và khung giờ với dòng {seen[key]}")
            continue
        seen[key] = line
        items.append({"date": d, "hour": h, "ticket_count": int(v), "_line": line})
    return items, problems


def preview_with_changes(items):
    """So voi so ve da nhap: dong nao moi, dong nao se thay so cu, dong nao khong doi."""
    dates = sorted({i["date"] for i in items})
    old = {(t["date"], t["hour"]): t["ticket_count"]
           for t in (safe_get("/tickets", {"date_from": dates[0], "date_to": dates[-1]}) or [])}
    out = []
    for i in items:
        prev = old.get((i["date"], i["hour"]))
        dvi = f"{i['date'][8:]}/{i['date'][5:7]}"
        where = f"Ngày {dvi}" if i["hour"] is None else f"Khung {i['hour']:02d}:00 ngày {dvi}"
        kind = "new" if prev is None else "same" if prev == i["ticket_count"] else "replace"
        out.append({"line": i.pop("_line"), "date_vi": dvi, "hour_vi": "Cả ngày" if i["hour"] is None else f"{i['hour']:02d}h",
                    "new": i["ticket_count"], "old": prev, "kind": kind, "where": where,
                    "change": {"new": "Mới", "same": "Không đổi"}.get(kind, f"Thay {fmt_int(prev)} → {fmt_int(i['ticket_count'])}")})
    return out


st.markdown("""<style>
.sc-check { padding: 10px 14px; margin: 8px 0; font-size: .86rem; line-height: 1.55; border-left: 3px solid; }
.sc-check ul { margin: 4px 0 0 18px; padding: 0; } .sc-check b { font-weight: 600; }
.sc-check.bad { background: #FAEEEB; border-color: var(--danger); color: #5B1A12; }
.sc-check.warn { background: #FBF4E4; border-color: var(--warn); color: #5B3F07; }
.sc-check.ok { background: #EEF5EF; border-color: var(--ok); color: #24452C; }
</style>""", unsafe_allow_html=True)


with right, st.container(border=True):
    st.markdown('<div class="sc-eyebrow" style="margin-bottom:6px">Nhập từ tệp CSV / Excel</div>', unsafe_allow_html=True)
    kind = st.radio("Tệp mẫu", ["Từng giờ", "Cả ngày"], horizontal=True, key="tpl_kind")
    tpl = template_df("hour" if kind == "Từng giờ" else "day")
    d1, d2 = st.columns(2)
    d1.download_button("Tải mẫu Excel", to_xlsx(tpl), f"mau_so_cuong_ve_{day_s}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       icon=":material/download:", width="stretch")
    d2.download_button("Tải mẫu CSV", tpl.to_csv(index=False).encode("utf-8-sig"), f"mau_so_cuong_ve_{day_s}.csv",
                       "text/csv", icon=":material/download:", width="stretch")
    up = st.file_uploader("Chọn tệp đã điền", type=["csv", "xlsx"], key=f"tk_up_{st.session_state.get('tk_up_v', 0)}",
                          help="Điền cột ticket_count rồi tải lên. Dòng để trống ticket_count sẽ bỏ qua.")
    if up is not None:
        try:
            raw = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
        except Exception as e:   # tep hong / sai dinh dang
            st.error(f"Không đọc được tệp: {e}")
            raw = None
        if raw is not None:
            items, problems = parse_upload(raw)
            if problems:
                st.markdown('<div class="sc-check bad"><b>Cần sửa trước khi nhập</b><ul>'
                            + "".join(f"<li>{p}</li>" for p in problems[:12])
                            + (f"<li>… và {len(problems) - 12} lỗi khác</li>" if len(problems) > 12 else "")
                            + "</ul></div>", unsafe_allow_html=True)
            if not items and not problems:
                st.warning("Tệp chưa có dòng nào điền số vé.")
            if items:
                prev = preview_with_changes(items)
                changes = [r for r in prev if r["kind"] == "replace"]
                news = sum(1 for r in prev if r["kind"] == "new")
                same = sum(1 for r in prev if r["kind"] == "same")
                lines = [f"{r['where']} sẽ thay {fmt_int(r['old'])} vé bằng {fmt_int(r['new'])} vé" for r in changes[:4]]
                if len(changes) > 4:
                    lines.append(f"… và {len(changes) - 4} khung khác được thay")
                st.markdown(f'<div class="sc-check {"warn" if changes else "ok"}"><b>{news} dòng mới · {len(changes)} dòng thay số cũ'
                            f' · {same} dòng không đổi</b>' + ("<ul>" + "".join(f"<li>{x}</li>" for x in lines) + "</ul>"
                                                              if lines else "") + "</div>", unsafe_allow_html=True)
                show = pd.DataFrame([{"Dòng": str(r["line"]), "Ngày": r["date_vi"], "Giờ": r["hour_vi"],
                                      "Số vé": fmt_int(r["new"]), "Thay đổi": r["change"]} for r in prev])
                st.dataframe(show, hide_index=True, width="stretch", height=min(300, 38 + 35 * len(show)))
                total = sum(i["ticket_count"] for i in items)
                if st.button(f"Nhập {len(items)} dòng · tổng {fmt_int(total)} vé", type="primary", disabled=bool(problems),
                             help="Sửa các lỗi ở trên rồi tải lại tệp" if problems else None):
                    try:
                        api_post("/tickets/bulk", items)
                        flash(f"Đã nhập {len(items)} dòng vé · {news} mới, {len(changes)} thay số cũ")
                        st.session_state["tk_up_v"] = st.session_state.get("tk_up_v", 0) + 1   # xoa tep da chon
                        st.rerun()
                    except ApiError as e:
                        st.error(str(e))

st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
view = st.segmented_control("Xem đối chiếu", ["Theo ngày (nhiều ngày)", "Theo giờ trong 1 ngày"],
                            default="Theo ngày (nhiều ngày)", key="rec_view")

if view != "Theo giờ trong 1 ngày":
    rng = st.date_input("Khoảng ngày đối chiếu", value=(day - timedelta(days=6), day), max_value=local_today(),
                        format="DD/MM/YYYY", key="rec_range")
    if not isinstance(rng, (tuple, list)) or len(rng) != 2:
        st.info("Chọn ngày bắt đầu và ngày kết thúc.")
        st.stop()
    rr = safe_get("/tickets/reconciliation_range", {"date_from": rng[0].isoformat(), "date_to": rng[1].isoformat()})
    if rr is None:
        st.stop()
    rate = rr["gap_rate_pct"]
    kpi_row([
        kpi("Lượt vào lòng cầu", fmt_int(rr["total_entries"]), f"{len(rr['days'])} ngày", "primary"),
        kpi("Số cuống vé", fmt_int(rr["total_tickets"]),
            f"{rr['days_with_tickets']}/{len(rr['days'])} ngày đã nhập vé", "info"),
        kpi("Chênh lệch", fmt_int(rr["gap"]), f"so trên {fmt_int(rr['compared_entries'])} lượt của các ngày đã nhập vé",
            "warn" if (rr["gap"] or 0) > 0 else "ok"),
        kpi("Tỷ lệ chênh lệch", "–" if rate is None else f"{rate:.1f}%",
            f"lệch nhiều nhất ngày {rr['worst_day'][8:]}/{rr['worst_day'][5:7]}" if rr["worst_day"] else "",
            "danger" if (rate or 0) >= 10 else "warn" if (rate or 0) > 0 else "ok"),
    ])
    dd = pd.DataFrame(rr["days"])
    dd["Ngày"] = dd["date"].map(lambda x: f"{x[8:]}/{x[5:7]}")
    with st.container(border=True):
        st.markdown('<div class="sc-eyebrow" style="margin-bottom:6px">Theo ngày</div>', unsafe_allow_html=True)
        if HAS_PLOTLY:
            fig = go.Figure()
            fig.add_bar(x=dd["Ngày"], y=dd["entries"], name="Lượt vào cầu", marker_color=COLORS["primary"])
            fig.add_bar(x=dd["Ngày"], y=dd["tickets"], name="Số cuống vé", marker_color=COLORS["ochre"])
            if dd["gap_rate_pct"].notna().any():
                fig.add_scatter(x=dd["Ngày"], y=dd["gap_rate_pct"], name="Tỷ lệ chênh lệch (%)", yaxis="y2",
                                mode="lines+markers", line=dict(color=COLORS["blue"], width=2))
                fig.update_layout(yaxis2=dict(overlaying="y", side="right", ticksuffix="%", showgrid=False))
            st.plotly_chart(style_fig(fig, 320), width="stretch")
        mode_vi = {"day": "cả ngày", "hour": "theo giờ", None: "chưa nhập"}
        show = pd.DataFrame({
            "Ngày": dd["date"].map(lambda x: f"{x[8:]}/{x[5:7]}/{x[:4]}"),
            "Lượt vào": dd["entries"], "Nhập vé": dd["mode"].map(lambda m: mode_vi.get(m, "chưa nhập")),
            "Số vé": dd["tickets"], "Chênh lệch": dd["gap"], "Tỷ lệ (%)": dd["gap_rate_pct"],
        }).astype(object)
        st.dataframe(show.where(show.notna(), "–").astype(str), hide_index=True, width="stretch")
        buf = io.BytesIO()
        show.to_excel(buf, index=False)
        st.download_button("Tải bảng đối chiếu (Excel)", buf.getvalue(),
                           f"doi_chieu_ve_{rng[0].isoformat()}_{rng[1].isoformat()}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           icon=":material/download:")
    st.stop()

rec = safe_get("/tickets/reconciliation", {"date": day_s})
if rec is None:
    st.stop()

rate = rec["gap_rate_pct"]
kpi_row([
    kpi("Lượt vào lòng cầu", fmt_int(rec["entries_counted"]), "camera đếm", "primary"),
    kpi("Số cuống vé", fmt_int(rec["tickets_sold"]), "chưa nhập" if rec["tickets_sold"] is None else "", "info"),
    kpi("Chênh lệch", fmt_int(rec["gap"]),
        "lượt vào − số vé" if rec["mode"] == "day" else f"chỉ tính các giờ đã nhập vé ({fmt_int(rec['compared_entries'])} lượt vào)",
        "warn" if (rec["gap"] or 0) > 0 else "ok"),
    kpi("Tỷ lệ chênh lệch", "–" if rate is None else f"{rate:.1f}%", "",
        "danger" if (rate or 0) >= 10 else "warn" if (rate or 0) > 0 else "ok"),
])

rows = rec["by_hour"]
if rows:
    df = pd.DataFrame(rows)
    df["Giờ"] = df["hour"].map(lambda h: f"{h:02d}h")
    with st.container(border=True):
        st.markdown('<div class="sc-eyebrow" style="margin-bottom:6px">Theo giờ trong ngày</div>', unsafe_allow_html=True)
        if HAS_PLOTLY:
            fig = go.Figure()
            fig.add_bar(x=df["Giờ"], y=df["entries"], name="Lượt vào cầu", marker_color=COLORS["primary"])
            if df["tickets"].notna().any():
                fig.add_bar(x=df["Giờ"], y=df["tickets"], name="Số cuống vé", marker_color=COLORS["ochre"])
            st.plotly_chart(style_fig(fig, 300), width="stretch")
        show = df[["Giờ", "entries", "tickets", "gap", "gap_rate_pct"]].astype(object).where(
            df[["Giờ", "entries", "tickets", "gap", "gap_rate_pct"]].notna(), "–").astype(str).rename(columns={
            "entries": "Lượt vào", "tickets": "Số vé", "gap": "Chênh lệch", "gap_rate_pct": "Tỷ lệ (%)"})
        st.dataframe(show, hide_index=True, width="stretch")
else:
    empty_state("Chưa có lượt vào cầu nào trong ngày này",
                "Đối chiếu cần lượt vào do hai camera chân cầu đếm. Chọn ngày khác, hoặc xem đối chiếu theo nhiều ngày.")

with st.expander("Số vé đã nhập trong ngày"):
    tickets = safe_get("/tickets", {"date_from": day_s, "date_to": day_s}) or []
    for t in tickets:
        c1, c2 = st.columns([5, 1])
        c1.write(f"**{'Cả ngày' if t['hour'] is None else str(t['hour']) + 'h'}**: {fmt_int(t['ticket_count'])} vé · "
                 f"nhập bởi {t['entered_by']} lúc {fmt_time(t['created_at'], '%H:%M %d/%m')}")
        if c2.button("Xóa", key=f"del{t['id']}"):
            try:
                api_delete(f"/tickets/{t['id']}")
                flash(f"Đã xóa số vé {'cả ngày' if t['hour'] is None else str(t['hour']) + 'h'}", ":material/delete:")
                st.rerun()
            except ApiError as e:
                st.error(str(e))
    if not tickets:
        st.caption("Chưa nhập số vé cho ngày này. Nhập tay ở khung bên trái hoặc tải tệp Excel ở khung bên phải.")
