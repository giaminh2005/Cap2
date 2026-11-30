"""
backend/messages.py  —  Noi dung tin nhan Telegram (dinh dang HTML)
=====================================================================
Nguyen tac trinh bay (30/11/2026, doc tren dien thoai cho de):
  - Dong dau: 1 bieu tuong + TIEU DE IN HOA dam; dong 2: gio nghieng.
  - Chia KHOI ngan (toi da ~4 dong), cach nhau 1 dong trong; moi khoi co ten in dam.
  - So lieu in dam, nhan chu thuong; moi dong 1 y; it bieu tuong.
  - Viec can lam dat CUOI tin, bat dau bang "👉".

    status_block(db)          khoi tinh hinh dung chung
    status_message(db)        tin /tinhhinh
    event_message(db, ...)    tin cho tung su kien camera gui len
    incident_closed_message   tin dong su co
    today_message(db)         tin /homnay
    forecast_message(db)      tin /dubao (du bao + lich tang nguoi)
    demographics_message(db)  chu thich cho anh /cocau
    cameras_message(db)       tin /camera
    morning_message(db)       ban tin dau ngay (luc mo cua)
    daily_report_message(r)   tom tat bao cao ngay (kem PDF)
    weekly_message(r, prev)   tom tat bao cao tuan (kem PDF)
"""

from datetime import datetime, timedelta
from html import escape

from .models import OccupancySnapshot, get_config, get_state
from .timeutil import local_now, to_local

LEVEL = {  # ma muc -> (bieu tuong, ten)
    "OK": ("🟢", "An toàn"), "WARNING": ("🟡", "Cảnh báo Vàng"), "ALERT": ("🟠", "Vàng · đang xác nhận"),
    "CRITICAL": ("🔴", "Quá tải"),
}
FOOT = "<i>SmartCau AI · Chùa Cầu Hội An</i>"
WEEKDAY_VI = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]


def bar(value: int, cap: int, width: int = 10) -> str:
    cap = max(1, cap)
    filled = min(width, round(value / cap * width))
    color = "🟥" if value > cap else "🟨" if value >= cap * 0.75 else "🟩"
    return color * filled + "⬜" * (width - filled)


def num(v) -> str:
    """1234 -> 1.234 ; 3.5 -> 3,5 (kieu Viet Nam)."""
    if v is None:
        return "–"
    if isinstance(v, float) and not v.is_integer():
        return f"{v:.1f}".replace(".", ",")
    return f"{int(v):,}".replace(",", ".")


def pct_txt(ch) -> str:
    if ch is None:
        return ""
    return "➖ 0%" if ch == 0 else f"{'📈' if ch > 0 else '📉'} {ch:+d}%"


def _level(db) -> str:
    latest = db.query(OccupancySnapshot).order_by(OccupancySnapshot.timestamp.desc()).first()
    if latest is None or datetime.utcnow() - latest.timestamp > timedelta(seconds=30):
        return "OK"
    return latest.status or "OK"


def _stamp() -> str:
    return local_now().strftime("%H:%M · %d/%m/%Y")


def _head(icon_title: str, sub: str = None) -> str:
    return f"{icon_title}\n<i>🕒 {sub or _stamp()}</i>"


def status_block(db, level: str = None) -> str:
    from .routers.alerts import Incident
    from .routers.bridge import _get_bridge_state, cameras
    from .routers.insights import live

    cfg = get_config(db)
    st = _get_bridge_state(db)
    lv = live(db)
    onb, cap = get_state(db).current_count, cfg.alert_threshold
    level = level or _level(db)
    icon, name = LEVEL.get(level, LEVEL["OK"])
    trend = {"tăng": "📈 Đang tăng", "giảm": "📉 Đang giảm"}.get(lv["trend"], "➖ Ổn định")
    lines = [
        f"{icon} <b>{name}</b> · <b>{onb}/{cap}</b> người trên cầu ({round(onb / max(1, cap) * 100)}%)",
        bar(onb, cap),
        f"🌉 Chân cầu 1: <b>{st.num1}</b>   Chân cầu 2: <b>{st.num2}</b>",
        "",
        f"{trend} · vào {num(lv['in_per_min'])} · ra {num(lv['out_per_min'])} người/phút",
    ]
    if lv["minutes_to_full"] is not None and onb <= cap and level != "CRITICAL":
        lines.append(f"⏳ Dự kiến đầy sau khoảng <b>{lv['minutes_to_full']:.0f} phút</b>")
    if lv["wait_label"]:
        lines.append(f"⌛ Thời gian chờ dự kiến: <b>{lv['wait_label']}</b>")
    lines.append(f"🎫 Hôm nay: <b>{num(st.dem)}</b> lượt vào cầu")
    cams = cameras(db)
    lines.append("📷 " + "   ".join(f"Cam {c['camera_id']} {'✅' if c['online'] else '❌'}" for c in cams))
    inc = db.query(Incident).filter(Incident.closed_at.is_(None)).order_by(Incident.id.desc()).first()
    if inc is not None:
        mins = int((datetime.utcnow() - inc.opened_at).total_seconds() // 60)
        lines.append(f"🚨 Sự cố #{inc.id} · {mins} phút · "
                     + (f"đã xác nhận bởi {escape(inc.acked_by or '')}" if inc.acked_at else "<b>chưa ai xác nhận</b>"))
    return "\n".join(lines)


def status_message(db) -> str:
    return f"{_head('📍 <b>TÌNH HÌNH CHÙA CẦU</b>', local_now().strftime('%H:%M:%S · %d/%m/%Y'))}\n\n{status_block(db)}"


def event_message(db, event_type: str, count=None, camera_id=None, incident=None) -> str:
    """Tin cho su kien camera gui len. Tra ve None neu khong co mau rieng (dung tin goc)."""
    cfg = get_config(db)
    cap = cfg.alert_threshold
    cam = f"chân cầu {camera_id}" if camera_id else "camera"
    if event_type == "WARNING":
        head = "🟡 <b>CẢNH BÁO VÀNG · CẦU SẮP ĐẦY</b>"
        action = "👉 Nhắc khách đi chậm, không dừng giữa cầu.\n👉 Chuẩn bị điều tiết ở hai đầu cầu."
        level = "WARNING"
    elif event_type == "CRITICAL_ALERT":
        if incident is not None and (incident.alert_count or 1) > 1:
            mins = int((datetime.utcnow() - incident.opened_at).total_seconds() // 60)
            head = (f"🔴⏰ <b>NHẮC LẠI · VẪN QUÁ TẢI</b> (lần {incident.alert_count})\n"
                    f"Sự cố #{incident.id} kéo dài {mins} phút · cao nhất {incident.peak_count} người")
        else:
            head = ("🔴🔴 <b>CẢNH BÁO ĐỎ · QUÁ TẢI</b>\n"
                    f"Vượt sức chứa {cap} người liên tục 15 giây"
                    + (f" · Sự cố #{incident.id}" if incident is not None else ""))
        acked = incident is not None and incident.acked_at is not None
        action = ("👉 <b>Tạm dừng cho khách lên cầu</b>, hướng dẫn khách chờ ở đầu cầu."
                  + ("" if acked else "\n👉 Bấm <b>✅ Đã xử lý</b> khi đã có người ra điều tiết."))
        level = "CRITICAL"
    elif event_type == "GROUP_DETECTED":
        head = f"👥 <b>ĐOÀN KHÁCH LỚN</b> · khoảng <b>{count or '?'}</b> người đang đến {cam}"
        action = "👉 Chuẩn bị điều tiết, kiểm tra vé đoàn, chia nhóm lên cầu."
        level = None
    elif event_type == "CAMERA_LOST":
        head = f"📷❌ <b>MẤT TÍN HIỆU CAMERA {cam.upper()}</b>"
        action = "👉 Chuyển sang <b>đếm và điều tiết thủ công</b> ở đầu cầu này.\nCamera tự kết nối lại khi có tín hiệu."
        level = None
    elif event_type == "CAMERA_RESTORED":
        head = f"📷✅ <b>CAMERA {cam.upper()} HOẠT ĐỘNG LẠI</b>"
        action = "Hệ thống đếm tự động trở lại bình thường."
        level = None
    else:
        return None
    return f"{_head(head)}\n\n{status_block(db, level)}\n\n{action}"


def incident_closed_message(db, inc, reason: str, by: str) -> str:
    dur = int(((inc.closed_at or datetime.utcnow()) - inc.opened_at).total_seconds())
    handled = (f"✅ Xác nhận bởi <b>{escape(inc.acked_by or '')}</b> sau {int((inc.acked_at - inc.opened_at).total_seconds())} giây"
               if inc.acked_at else "⚠️ Không có người xác nhận")
    how = "tự động (dưới ngưỡng Vàng liên tục 15 giây)" if reason == "auto" else f"thủ công bởi {escape(by)}"
    return (f"{_head(f'✅ <b>HẾT QUÁ TẢI · SỰ CỐ #{inc.id} ĐÃ ĐÓNG</b>')}\n\n"
            f"<b>Diễn biến</b>\n"
            f"⏱ Từ {to_local(inc.opened_at):%H:%M} · kéo dài <b>{dur // 60} phút {dur % 60} giây</b>\n"
            f"👥 Cao nhất <b>{inc.peak_count}</b> người · {inc.alert_count} lần cảnh báo\n"
            f"{handled}\n🔒 Đóng {how}\n\n{status_block(db)}\n\n"
            "👉 Có thể cho khách lên cầu trở lại.")


def _today_demographics(db):
    from .models import VisitEvent
    from .routers.demographics import summarize_visits
    from .timeutil import local_day_range_utc
    now = local_now()
    s, e = local_day_range_utc(now, now)
    return summarize_visits(db.query(VisitEvent).filter(VisitEvent.timestamp >= s, VisitEvent.timestamp < e).all())


def _dem_lines(dem: dict) -> list:
    n = dem.get("identified") or 0
    if not n:
        return []
    g, o = dem.get("gender", {}), dem.get("origin", {})
    ages = dem.get("age_range", {})
    top_age = max(ages, key=ages.get) if ages and max(ages.values()) else None
    o_known = o.get("Trong nuoc", 0) + o.get("Nuoc ngoai", 0)
    out = [f"🚹 Nam <b>{round(g.get('Man', 0) / n * 100)}%</b>   🚺 Nữ <b>{round(g.get('Woman', 0) / n * 100)}%</b>"
           + (f"   · đông nhất {top_age} tuổi" if top_age else "")]
    if o_known:
        out.append(f"🌏 Trong nước/châu Á <b>{round(o.get('Trong nuoc', 0) / o_known * 100)}%</b>   "
                   f"Quốc tế <b>{round(o.get('Nuoc ngoai', 0) / o_known * 100)}%</b> <i>(ước lượng)</i>")
    out.append(f"<i>{num(n)} khách nhận diện được · {num(dem.get('unknown', 0))} không xác định</i>")
    return out


def today_message(db) -> str:
    from .routers.alerts import Incident
    from .routers.bridge import _get_bridge_state
    from .routers.insights import live, staffing_text
    from .timeutil import local_day_range_utc

    now = local_now()
    st = _get_bridge_state(db)
    lv = live(db)
    s, e = local_day_range_utc(now, now)
    inc = db.query(Incident).filter(Incident.opened_at >= s, Incident.opened_at < e).all()
    peak = (db.query(OccupancySnapshot.count).filter(OccupancySnapshot.timestamp >= s, OccupancySnapshot.timestamp < e)
            .order_by(OccupancySnapshot.count.desc()).first())
    hours = [f for f in lv["forecast"] if f["actual"]] if lv["forecast"] else []
    busiest = max(hours, key=lambda f: f["actual"]) if hours else None
    lines = [_head(f"📊 <b>HÔM NAY TẠI CHÙA CẦU</b> · {WEEKDAY_VI[now.weekday()]} {now:%d/%m}", f"Tính đến {now:%H:%M}"),
             "", "<b>Lượt khách</b>", f"🎫 Vào cầu: <b>{num(st.dem)}</b> lượt"]
    if lv.get("vs_last_week_pct") is not None:
        lines.append(f"↔️ So với {WEEKDAY_VI[now.weekday()].lower()} tuần trước cùng giờ: <b>{pct_txt(lv['vs_last_week_pct'])}</b>"
                     f" ({num(lv['last_week_same_time'])} lượt)")
    elif lv["today_vs_usual"] is not None:
        lines.append(f"↔️ So với ngày thường cùng giờ: <b>{pct_txt(round((lv['today_vs_usual'] - 1) * 100))}</b>")
    if busiest:
        lines.append(f"⏰ Giờ đông nhất: <b>{busiest['hour']}h</b> ({num(busiest['actual'])} lượt)")
    if peak:
        lines.append(f"👥 Cao nhất cùng lúc: <b>{peak[0]}</b> người")
    lines += ["", "<b>An toàn</b>",
              f"🚨 Sự cố quá tải: <b>{len(inc)}</b>"
              + (f" · {sum(1 for i in inc if i.closed_at is None)} đang mở" if inc else "")]
    dem = _dem_lines(_today_demographics(db))
    if dem:
        lines += ["", "<b>Cơ cấu khách</b>"] + dem
    if lv["expected_rest_of_day"]:
        lines += ["", "<b>Dự báo</b>",
                  f"🔮 Thêm khoảng <b>{num(lv['expected_rest_of_day'])}</b> lượt đến cuối ngày"
                  + (f", cao điểm <b>{lv['expected_peak']['hour']}h</b>" if lv["expected_peak"] else "")]
        if lv.get("staffing"):
            lines.append("👮 " + staffing_text(lv["staffing"]))
    return "\n".join(lines) + f"\n\n<b>Ngay lúc này</b>\n{status_block(db)}"


def forecast_message(db) -> str:
    from .routers.insights import live
    now = local_now()
    lv = live(db)
    lines = [_head("🔮 <b>DỰ BÁO PHẦN CÒN LẠI HÔM NAY</b>"), ""]
    if not lv["forecast"]:
        return "\n".join(lines + ["Chưa đủ dữ liệu: cần ít nhất 1 tuần cùng thứ để dự báo."])
    rest = [f for f in lv["forecast"] if f["hour"] > now.hour and 6 <= f["hour"] <= 22]
    top = max([f["expected"] for f in rest] + [1])
    lines.append(f"Dựa trên {lv['history_days']} tuần cùng thứ, hôm nay đang "
                 + (f"<b>{'đông' if lv['today_vs_usual'] >= 1 else 'vắng'} hơn {abs(round((lv['today_vs_usual'] - 1) * 100))}%</b>"
                    if lv["today_vs_usual"] and lv["today_vs_usual"] != 1 else "<b>như ngày thường</b>") + ".")
    if rest:
        busy = {h for w in lv.get("staffing") or [] for h in range(w["from"], w["to"])}
        rows = [f"{f['hour']:>2}h {'█' * max(0, round(f['expected'] / top * 10)):<10} {num(round(f['expected']))}"
                + (" ⚠" if f["hour"] in busy else "") for f in rest]
        lines.append("<code>" + "\n".join(rows) + "</code>")
    if lv["expected_rest_of_day"]:
        lines.append(f"Tổng thêm khoảng <b>{num(lv['expected_rest_of_day'])}</b> lượt.")
    if lv.get("staffing"):
        lines += ["", "<b>👮 Lịch tăng người (⚠)</b>"]
        for w in lv["staffing"]:
            lines.append(f"• <b>{w['from']}h–{w['to']}h</b> · khoảng {num(w['entries'])} lượt"
                         + (" · <b>rất đông</b>" if w["level"] == "cao" else ""))
        lines.append("👉 Bố trí thêm người soát vé và điều tiết <b>trước</b> các khung giờ trên 15 phút.")
    else:
        lines.append("\n✅ Không có khung giờ nào cần tăng người.")
    return "\n".join(lines)


def demographics_message(db, days: int = 1) -> str:
    """Chu thich ngan cho anh bieu do co cau khach."""
    if days <= 1:
        dem = _today_demographics(db)
        title = "👥 <b>CƠ CẤU KHÁCH HÔM NAY</b>"
    else:
        from .models import VisitEvent
        from .routers.demographics import summarize_visits
        from .timeutil import local_day_range_utc
        now = local_now()
        s, e = local_day_range_utc(now - timedelta(days=days - 1), now)
        dem = summarize_visits(db.query(VisitEvent).filter(VisitEvent.timestamp >= s, VisitEvent.timestamp < e).all())
        title = f"👥 <b>CƠ CẤU KHÁCH {days} NGÀY QUA</b>"
    body = _dem_lines(dem) or ["Chưa có khách nào được nhận diện."]
    return "\n".join([title, ""] + body + ["", "<i>Ước lượng bằng AI, không lưu ảnh khuôn mặt.</i>"])


def cameras_message(db) -> str:
    from .routers.bridge import cameras
    lines = [_head("📷 <b>TRẠNG THÁI CAMERA</b>"), ""]
    for c in cameras(db):
        if c["online"]:
            lines.append(f"✅ <b>Camera {c['camera_id']}</b> · {num(c.get('fps') or 0)} khung/giây"
                         + (f" · máy {escape(c['machine'])}" if c.get("machine") else ""))
            lines.append(f"    Nhận diện khách: {'bật' if c.get('demographics') else 'tắt'}"
                         f" · gửi cảnh báo: {'có' if c.get('sends_alerts') else 'không'}")
        else:
            ago = c.get("seconds_ago")
            lines.append(f"❌ <b>Camera {c['camera_id']}</b> · "
                         + (f"mất tín hiệu {ago // 60} phút trước" if ago is not None else "chưa từng chạy"))
    return "\n".join(lines)


def morning_message(db) -> str:
    from .routers.bridge import BridgeCrossing, cameras
    from .routers.insights import live
    from .timeutil import local_day_range_utc

    cfg = get_config(db)
    now = local_now()
    y = now - timedelta(days=1)
    s, e = local_day_range_utc(y, y)
    y_in = db.query(BridgeCrossing).filter(BridgeCrossing.timestamp >= s, BridgeCrossing.timestamp < e,
                                           BridgeCrossing.direction == "in").count()
    lv = live(db)
    cams = cameras(db)
    off = [c for c in cams if not c["online"]]
    lines = [_head("☀️ <b>CHÀO BUỔI SÁNG · CHÙA CẦU MỞ CỬA</b>",
                   f"{WEEKDAY_VI[now.weekday()]} {now:%d/%m/%Y} · mở cửa {cfg.open_time}–{cfg.close_time}"),
             "", "<b>Hôm qua</b>", f"🎫 <b>{num(y_in)}</b> lượt vào cầu", "", "<b>Hôm nay</b>"]
    if lv["forecast"]:
        total = sum(f["expected"] for f in lv["forecast"])
        lines.append(f"🔮 Dự báo khoảng <b>{num(round(total))}</b> lượt"
                     + (f", cao điểm <b>{lv['expected_peak']['hour']}h</b>" if lv["expected_peak"] else ""))
        for w in lv.get("staffing") or []:
            lines.append(f"👮 Tăng người <b>{w['from']}h–{w['to']}h</b> (~{num(w['entries'])} lượt)")
    else:
        lines.append("🔮 Chưa đủ dữ liệu các tuần trước để dự báo.")
    lines.append(f"⚖️ Sức chứa <b>{cfg.alert_threshold}</b> người · Vàng từ {max(1, round(cfg.alert_threshold * 0.75))}")
    lines += ["", "<b>Thiết bị</b>",
              "📷 " + "   ".join(f"Cam {c['camera_id']} {'✅' if c['online'] else '❌'}" for c in cams)]
    if off:
        lines.append("👉 <b>Hãy bật camera " + ", ".join(str(c["camera_id"]) for c in off) + "</b> trước khi đón khách.")
    lines.append("\nBấm các nút bên dưới hoặc gõ /menu để xem nhanh.")
    return "\n".join(lines)


def daily_report_message(r: dict, tickets_missing: bool = False) -> str:
    k = r["kpis"]

    def pct(v):
        return "–" if v is None else f"{v:.0f}%"

    d = r["date_to"]
    wd = WEEKDAY_VI[datetime.strptime(d, "%Y-%m-%d").weekday()]
    lines = [f"📋 <b>BÁO CÁO NGÀY {d[8:]}/{d[5:7]}/{d[:4]}</b>", f"<i>{wd}</i>", "",
             "<b>Lượt khách</b>",
             f"🎫 Vào cầu: <b>{num(r['total_entries'])}</b> · qua mặt tiền: {num(r['facade_passes'])}"]
    lw = r.get("same_weekday_last_week")
    if lw and lw.get("total_entries"):
        ch = round((r["total_entries"] - lw["total_entries"]) / lw["total_entries"] * 100)
        lines.append(f"↔️ So với {wd.lower()} tuần trước: <b>{pct_txt(ch)}</b> ({num(lw['total_entries'])} lượt)")
    lines.append(f"👥 Đông nhất: <b>{r['peak_count']}</b> người cùng lúc"
                 + (f" · giờ cao điểm <b>{r['peak_hour']}h</b>" if r["peak_hour"] is not None else ""))
    lines += ["", "<b>An toàn</b>",
              f"🚨 Sự cố quá tải: <b>{r['incidents']}</b> · phút vượt sức chứa: <b>{k['o1_minutes_over']}</b>",
              f"✅ Xử lý trong 3 phút: {pct(k['o4_handled_within_3min_pct'])} · báo sai: {pct(k['o5_false_alarm_pct'])}",
              f"🟡 Cảnh báo Vàng: {r['alerts']['WARNING']} · 👥 đoàn lớn: {r['alerts']['GROUP_DETECTED']}"]
    dem = r.get("demographics") or {}
    if dem.get("identified"):
        g, o = dem.get("gender", {}), dem.get("origin", {})
        lines += ["", "<b>Cơ cấu khách</b>",
                  f"Nam {g.get('Man', 0)} · Nữ {g.get('Woman', 0)} · "
                  f"trong nước/châu Á {o.get('Trong nuoc', 0)} · quốc tế {o.get('Nuoc ngoai', 0)}"]
    lines += ["", "<b>Vé</b>"]
    if k["o8_gap_rate_pct"] is not None:
        lines.append(f"🎟 Chênh lệch vé: <b>{k['o8_gap_rate_pct']}%</b>")
    elif tickets_missing:
        lines.append("⚠️ <b>Chưa nhập số cuống vé hôm nay</b> → chưa tính được chênh lệch vé.\n"
                     "👉 Nhập ở trang Đối chiếu vé.")
    else:
        lines.append("🎟 Chưa có số liệu vé.")
    lines.append("\n📎 Báo cáo đầy đủ trong tệp PDF đính kèm.")
    return "\n".join(lines) + f"\n\n{FOOT}"


def _change(cur, prev) -> str:
    if not prev:
        return "" if not cur else " (tuần trước chưa có số liệu)"
    pct = round((cur - prev) / prev * 100)
    return f" ({'📈' if pct > 0 else '📉' if pct < 0 else '➖'} {pct:+d}% so với tuần trước: {num(prev)})"


def weekly_message(r: dict, prev: dict) -> str:
    """Bao cao tuan: tong luot, so voi tuan truoc, ngay dong nhat / vang nhat, gio cao diem, su co, KPI."""
    from datetime import datetime as _dt
    k, pk = r["kpis"], prev["kpis"]

    def d(s):
        return f"{s[8:]}/{s[5:7]}"

    def pct(v):
        return "–" if v is None else f"{v:.0f}%"

    days = [x for x in r["by_day"]]
    busiest = max(days, key=lambda x: x["entries"]) if days else None
    quiet = min(days, key=lambda x: x["entries"]) if days else None
    wd = (lambda s: WEEKDAY_VI[_dt.strptime(s, "%Y-%m-%d").weekday()])
    avg = round(r["total_entries"] / max(1, len(days)))
    lines = [f"📅 <b>BÁO CÁO TUẦN {d(r['date_from'])} – {d(r['date_to'])}/{r['date_to'][:4]}</b>", "",
             "<b>Lượt khách</b>",
             f"🎫 Tổng lượt vào cầu: <b>{num(r['total_entries'])}</b>{_change(r['total_entries'], prev['total_entries'])}",
             f"📊 Trung bình <b>{num(avg)}</b> lượt/ngày"]
    if busiest and busiest["entries"]:
        lines.append(f"🏆 Đông nhất: <b>{wd(busiest['date'])} {d(busiest['date'])}</b> · {num(busiest['entries'])} lượt")
        lines.append(f"🌙 Vắng nhất: {wd(quiet['date'])} {d(quiet['date'])} · {num(quiet['entries'])} lượt")
        short = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
        bars = "\n".join(f"{short[_dt.strptime(x['date'], '%Y-%m-%d').weekday()]} {d(x['date'])} "
                         f"{'█' * max(0, round(x['entries'] / max(1, busiest['entries']) * 10)):<10} {num(x['entries'])}"
                         for x in days)
        lines.append(f"<code>{bars}</code>")
    if r["peak_hour"] is not None:
        lines.append(f"⏰ Giờ cao điểm: <b>{r['peak_hour']}h</b>"
                     + (f" · đông nhất cùng lúc <b>{r['peak_count']}</b> người" if r["peak_count"] else ""))
    lines += [
        "", "<b>An toàn</b>",
        f"🚨 Sự cố quá tải: <b>{r['incidents']}</b>{_change(r['incidents'], prev['incidents']) if prev['incidents'] or r['incidents'] else ''}",
        f"⏱ Phút vượt sức chứa: <b>{k['o1_minutes_over']}</b> (tuần trước {pk['o1_minutes_over']})",
        f"✅ Xử lý trong 3 phút: {pct(k['o4_handled_within_3min_pct'])} · báo sai: {pct(k['o5_false_alarm_pct'])}",
        f"🟡 Vàng: {r['alerts']['WARNING']} · 👥 đoàn lớn: {r['alerts']['GROUP_DETECTED']}"
        f" · 📷 mất tín hiệu: {r['alerts']['CAMERA_LOST']}",
    ]
    dem = r.get("demographics") or {}
    if dem.get("identified"):
        lines += ["", "<b>Cơ cấu khách</b>"] + _dem_lines(dem)
    if k["o8_gap_rate_pct"] is not None:
        lines += ["", f"🎟 Chênh lệch vé: <b>{k['o8_gap_rate_pct']}%</b>"]
    lines.append("\n📎 Báo cáo đầy đủ trong tệp PDF đính kèm.")
    return "\n".join(lines) + f"\n\n{FOOT}"
