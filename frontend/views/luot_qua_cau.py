"""
frontend/views/luot_qua_cau.py  —  MODULE M1 · F1.2, F1.3 (FR-02, FR-03)
Phu trach: MINH.
onbridge = num1 + num2 tu 2 camera chan cau, luot vao trong ngay (dem) va
thong ke theo gio / ngay / thang / nam / khoang thoi gian tuy chon.
"""

from datetime import timedelta

import pandas as pd
import streamlit as st

from common import (section, COLORS, HAS_PLOTLY, ApiError, api_post, count_up, empty_state, flash, fmt_int, has_role, kpi,
                    kpi_row, local_today, page_header, cached_get, safe_get, style_fig)

if HAS_PLOTLY:
    import plotly.graph_objects as go

page_header("Vận hành · Hai camera chân cầu", "Lượt qua cầu", "Số khách đang trên cầu tính từ hai camera chân cầu, và lượt vào cầu theo giờ, ngày, tháng, năm.")
st.markdown("""<style>
.sc-sel { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; margin: 4px 0 2px; padding: 10px 14px;
          border-left: 3px solid var(--ink); background: rgba(31,26,23,.04); font-family: var(--serif); font-size: 1.3rem;
          font-weight: 600; animation: sc-in .35s ease-out; }
.sc-sel .pin { font-family: var(--sans); font-size: .82rem; font-weight: 600; letter-spacing: .06em; color: #FBF4E8;
               background: var(--ink); padding: 3px 10px; }
.sc-sel small { font-family: var(--sans); font-size: .82rem; font-weight: 300; color: var(--muted); }
</style>""", unsafe_allow_html=True)


@st.fragment(run_every=2)
def live_state():
    s = safe_get("/bridge/state")
    if s is None:
        return
    kpi_row([
        kpi("Đang trên cầu (onbridge)", count_up("lq_onb", s["onbridge"]), "= num1 + num2", "primary"),
        kpi("Camera 1 (num1)", count_up("lq_n1", s["num1"]), "vào − ra ở chân cầu 1", "info"),
        kpi("Camera 2 (num2)", count_up("lq_n2", s["num2"]), "vào − ra ở chân cầu 2", "info"),
        kpi("Lượt vào hôm nay (dem)", count_up("lq_dem", s["dem"]), f"ngày {s['date'][8:]}/{s['date'][5:7]}/{s['date'][:4]}", "ok"),
    ])


live_state()

if has_role("admin", "quan_ly"):
    with st.expander("Đặt lại số người trên cầu (khi đếm tay thấy lệch)"):
        c1, c2 = st.columns([2, 1])
        also_dem = c1.checkbox("Đặt lại cả lượt vào hôm nay")
        if c2.button("Đặt lại về 0", type="primary"):
            try:
                api_post("/bridge/reset", params={"reset_dem": also_dem})
                flash("Đã đặt lại số người trên cầu về 0" + (" và lượt vào hôm nay" if also_dem else ""))
                st.rerun()
            except ApiError as e:
                st.error(str(e))

section("Thống kê lượt vào cầu")
GROUPS = {"Theo giờ": "hour", "Theo ngày": "day", "Theo tháng": "month", "Theo năm": "year"}
today = local_today()
with st.container(border=True):
    c1, c2 = st.columns([1, 2])
    group_vi = c1.selectbox("Gom nhóm", list(GROUPS), index=1)
    group = GROUPS[group_vi]
    default_from = {"hour": today, "day": today - timedelta(days=29), "month": today.replace(month=1, day=1),
                    "year": today.replace(year=today.year - 4, month=1, day=1)}[group]
    rkey = f"range_{group}"     # trang khac (Co cau khach, Lich su) co the dat san ky can xem qua session_state
    picked = c2.date_input("Khoảng thời gian", format="DD/MM/YYYY", key=rkey,
                           **({} if rkey in st.session_state else {"value": (default_from, today)}))

if not isinstance(picked, (tuple, list)) or len(picked) != 2:
    st.info("Chọn ngày bắt đầu và ngày kết thúc.")
    st.stop()

data = cached_get("/bridge/stats", {"group": group, "date_from": picked[0].isoformat(), "date_to": picked[1].isoformat()})
if data is None:
    st.stop()

days = (picked[1] - picked[0]).days + 1
kpi_row([
    kpi("Tổng lượt vào cầu", fmt_int(data["total_entries"]), f"{days} ngày", "primary"),
    kpi("Tổng lượt ra", fmt_int(data["total_exits"]), "", "info"),
    kpi("Trung bình mỗi ngày", fmt_int(round(data["total_entries"] / days)), "lượt vào", "ok"),
])

if not data["rows"]:
    empty_state("Chưa có lượt qua cầu nào trong khoảng thời gian này",
                "Lượt vào và ra được ghi khi khách đi qua vạch ở hai camera chân cầu. "
                "Thử chọn khoảng thời gian rộng hơn, hoặc kiểm tra trang Camera xem hai camera có đang hoạt động.")
    st.stop()


def label(period: str) -> str:
    if group == "hour":
        return f"{period[11:13]}h {period[8:10]}/{period[5:7]}"
    if group == "day":
        return f"{period[8:10]}/{period[5:7]}/{period[:4]}"
    if group == "month":
        return f"Tháng {period[5:7]}/{period[:4]}"
    return f"Năm {period}"


df = pd.DataFrame(data["rows"])
df["Thời gian"] = df["period"].map(label)
SUB = {"day": ("hour", "Lượt vào và ra theo giờ"), "month": ("day", "Lượt vào và ra theo ngày"),
       "year": ("month", "Lượt vào và ra theo tháng")}


def short(period: str) -> str:
    """Nhan ngan cho tieu de chi tiet: 28/11, Tháng 11/2026, Năm 2026."""
    return {"day": f"{period[8:10]}/{period[5:7]}", "month": f"Tháng {period[5:7]}/{period[:4]}"}.get(group, f"Năm {period}")


with st.container(border=True):
    if HAS_PLOTLY:
        sel_key = f"bars_{group}"
        prev = st.session_state.get(sel_key)
        pts = []
        if prev is not None:
            pts = (prev.get("selection", {}).get("points", []) if isinstance(prev, dict) else
                   (prev.selection.points if getattr(prev, "selection", None) else []))
        sel_idx = None
        if pts and group != "hour":
            hit = df.index[df["Thời gian"] == pts[0]["x"]]
            sel_idx = int(hit[0]) if len(hit) else None
        fig = go.Figure()
        fig.add_bar(x=df["Thời gian"], y=df["entries_cam1"], name="Vào ở chân cầu 1", marker_color=COLORS["primary"],
                    hovertemplate="%{x} · %{y} lượt<extra>Chân cầu 1</extra>")
        fig.add_bar(x=df["Thời gian"], y=df["entries_cam2"], name="Vào ở chân cầu 2", marker_color=COLORS["ochre"],
                    hovertemplate="%{x} · %{y} lượt<extra>Chân cầu 2</extra>")
        fig.update_layout(barmode="stack", clickmode="event+select")
        if sel_idx is not None:
            # Cot dang xem: dam + vien muc; cac cot khac mo di -> nguoi xem biet ngay dang xem cot nao
            fig.update_traces(selectedpoints=[sel_idx], selected=dict(marker=dict(opacity=1)),
                              unselected=dict(marker=dict(opacity=.28)), marker_line_color=COLORS["ink"])
            fig.update_traces(marker_line_width=[2.2 if i == sel_idx else 0 for i in range(len(df))])
            fig.add_annotation(x=df["Thời gian"].iloc[sel_idx], y=int(df["entries"].iloc[sel_idx]), text="▼ đang xem",
                               showarrow=False, yshift=14, font=dict(color=COLORS["ink"], size=11))
        st.plotly_chart(style_fig(fig, 340), width="stretch", on_select="rerun", selection_mode="points",
                                key=sel_key)
        if group == "hour":
            st.caption("Theo giờ là mức chi tiết nhất. Chọn Theo ngày để bấm từng cột xem lượt vào và ra theo giờ.")
        elif sel_idx is None:
            empty_state("Bấm vào một cột để xem chi tiết",
                        f"Chi tiết của cột được chọn hiện ngay dưới biểu đồ: {SUB[group][1].lower()}. "
                        "Bấm sang cột khác để đổi, bấm vào vùng trống để bỏ chọn.")
        else:
            p = df["period"].iloc[sel_idx]
            sub_group, sub_title = SUB[group]
            if group == "day":
                d_from = d_to = p
            elif group == "month":
                import calendar
                y, m = int(p[:4]), int(p[5:7])
                d_from, d_to = f"{p}-01", f"{p}-{calendar.monthrange(y, m)[1]:02d}"
            else:
                d_from, d_to = f"{p}-01-01", f"{p}-12-31"
            sub = cached_get("/bridge/stats", {"group": sub_group, "date_from": d_from, "date_to": d_to})
            st.markdown(f'<div class="sc-sel"><span class="pin">{short(p)}</span>{sub_title}'
                        + (f'<small>{fmt_int(sub["total_entries"])} lượt vào · {fmt_int(sub["total_exits"])} lượt ra</small>'
                           if sub else "") + "</div>", unsafe_allow_html=True)
            if sub and sub["rows"]:
                sd = pd.DataFrame(sub["rows"])
                xs = sd["period"].map(lambda v: f"{v[11:13]}h" if sub_group == "hour" else
                                      f"{v[8:10]}/{v[5:7]}" if sub_group == "day" else f"Tháng {v[5:7]}")
                f2 = go.Figure()
                f2.add_bar(x=xs, y=sd["entries_cam1"], name="Chân cầu 1", marker_color=COLORS["primary"])
                f2.add_bar(x=xs, y=sd["entries_cam2"], name="Chân cầu 2", marker_color=COLORS["ochre"])
                f2.add_scatter(x=xs, y=sd["exits"], name="Lượt ra", mode="lines+markers",
                               line=dict(color=COLORS["blue"], width=1.5))
                f2.update_layout(barmode="stack")
                st.plotly_chart(style_fig(f2, 280), width="stretch", key=f"sub_{group}_{p}")
            elif sub is not None:
                empty_state(f"{short(p)} chưa có lượt qua cầu", "Cột này không có dữ liệu chi tiết để hiển thị.")
    else:
        st.bar_chart(df.set_index("Thời gian")[["entries_cam1", "entries_cam2"]])

table = df[["Thời gian", "entries", "exits", "entries_cam1", "entries_cam2"]].rename(columns={
    "entries": "Lượt vào", "exits": "Lượt ra", "entries_cam1": "Vào ở chân cầu 1", "entries_cam2": "Vào ở chân cầu 2"})
st.dataframe(table, width="stretch", hide_index=True)
st.download_button("Xuất CSV", data=table.to_csv(index=False).encode("utf-8-sig"),
                   file_name=f"luot_qua_cau_{group}_{picked[0]}_{picked[1]}.csv", mime="text/csv")
