"""
backend/routers/insights.py  —  Nhan dinh & du bao (ho tro F5.1, FR-17)
========================================================================
Phu trach: MINH.

    GET /insights/live        xu huong 5 phut, du kien bao lau thi day cau, thoi gian cho
                              du kien (FR-17: duoi 3 / 3-5 / tren 5 phut), du bao luot vao
                              tung gio con lai trong ngay
    GET /insights/summary     cac cau nhan dinh tu dong cho trang Tong quan / Bao cao

Du bao dung "trung binh cung thu, cung gio trong 8 tuan gan nhat" nhan voi he so
"hom nay dong hon / vang hon binh thuong bao nhieu tinh den gio nay" - don gian,
giai thich duoc, khong can huan luyen. Chi dung de dieu phoi, khong phai so lieu chinh thuc.
"""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import VisitEvent, get_config, get_state
from ..timeutil import local_day_range_utc, local_now

router = APIRouter(prefix="/insights", tags=["Nhan dinh & du bao"])

WEEKS = 8
TREND_MIN = 5


def _crossings_between(db, start_loc: datetime, end_loc: datetime, direction: str):
    from .bridge import BridgeCrossing
    return [t for (t,) in db.query(BridgeCrossing.local_time).filter(
        BridgeCrossing.direction == direction, BridgeCrossing.local_time >= start_loc,
        BridgeCrossing.local_time < end_loc).all()]


def _hourly_in(db, start_loc: datetime, end_loc: datetime):
    """[24] luot vao theo gio trong [start_loc, end_loc) (gio dia phuong), CSDL tu dem."""
    from ..sqlagg import hourly
    from .bridge import BridgeCrossing
    return hourly(db, BridgeCrossing.local_time, [BridgeCrossing.direction == "in",
                                                  BridgeCrossing.local_time >= start_loc,
                                                  BridgeCrossing.local_time < end_loc])


_PROFILE_CACHE = {}   # (ngay, so luot cu) -> (profile, days): du lieu cac tuan truoc khong doi trong ngay


def _hourly_profile(db, now: datetime):
    """Trung binh luot vao theo gio cua cung thu trong WEEKS tuan truoc (khong tinh hom nay).
    Ket qua duoc nho lai: chi tinh lai khi sang ngay moi hoac co them du lieu cu (vd nap du lieu mau)."""
    from sqlalchemy import func

    from .bridge import BridgeCrossing
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    n_old = db.query(func.count(BridgeCrossing.id)).filter(
        BridgeCrossing.direction == "in", BridgeCrossing.local_time >= day0 - timedelta(days=7 * WEEKS),
        BridgeCrossing.local_time < day0).scalar()
    key = (day0.date(), n_old)
    if key in _PROFILE_CACHE:
        return _PROFILE_CACHE[key]
    # 1 truy van cho ca WEEKS tuan (CSDL tu dem theo ngay + gio), roi chi lay cac ngay cung thu
    from ..sqlagg import group_counts
    want = {(day0 - timedelta(days=7 * w)).strftime("%Y-%m-%d") for w in range(1, WEEKS + 1)}
    totals = [0] * 24
    seen = set()
    for d, h, n in group_counts(db, BridgeCrossing.local_time,
                                [BridgeCrossing.direction == "in",
                                 BridgeCrossing.local_time >= day0 - timedelta(days=7 * WEEKS),
                                 BridgeCrossing.local_time < day0], parts=("day", "hour")):
        if d in want and n:
            seen.add(d)
            totals[int(h)] += n
    days = len(seen)
    res = ([round(v / days, 1) for v in totals] if days else None, days)
    _PROFILE_CACHE.clear()
    _PROFILE_CACHE[key] = res
    return res


def wait_bucket(minutes):
    if minutes is None:
        return None
    if minutes < 3:
        return "Dưới 3 phút"
    if minutes <= 5:
        return "3–5 phút"
    return "Trên 5 phút"


def wait_bucket_en(minutes):
    if minutes is None:
        return None
    return "Under 3 min" if minutes < 3 else "3–5 min" if minutes <= 5 else "Over 5 min"


def wait_now(db, now: datetime = None) -> dict:
    """Phan nhe cua /live (khong du bao): toc do vao / ra 5 phut, xu huong, du kien day, thoi gian cho.
    Bang LED goi moi giay nen chi dung ham nay."""
    from sqlalchemy import func

    from .bridge import BridgeCrossing
    now = now or local_now()
    cap = get_config(db).alert_threshold
    onbridge = get_state(db).current_count
    since, until = now - timedelta(minutes=TREND_MIN), now + timedelta(seconds=1)

    def count(direction):
        return db.query(func.count(BridgeCrossing.id)).filter(
            BridgeCrossing.direction == direction, BridgeCrossing.local_time >= since,
            BridgeCrossing.local_time < until).scalar()
    in_rate, out_rate = count("in") / TREND_MIN, count("out") / TREND_MIN
    net = in_rate - out_rate
    minutes_to_full = round((cap + 1 - onbridge) / net, 1) if net > 0 and onbridge <= cap else None
    # FR-17: cho bao lau de co cho trong = so nguoi vuot / toc do khach roi cau
    wait = None
    if onbridge >= cap:
        wait = round((onbridge - cap + 1) / out_rate, 1) if out_rate > 0 else 99.0
    return {"cap": cap, "onbridge": onbridge, "in_rate": in_rate, "out_rate": out_rate, "net": net,
            "trend": "tăng" if net > 0.3 else "giảm" if net < -0.3 else "ổn định",
            "minutes_to_full": minutes_to_full, "wait": wait,
            "wait_label": wait_bucket(wait), "wait_label_en": wait_bucket_en(wait)}


@router.get("/live")
def live(db: Session = Depends(get_db)):
    now = local_now()
    w = wait_now(db, now)
    cap, onbridge, in_rate, out_rate, net = w["cap"], w["onbridge"], w["in_rate"], w["out_rate"], w["net"]
    trend, minutes_to_full, wait = w["trend"], w["minutes_to_full"], w["wait"]

    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today = _hourly_in(db, day0, now + timedelta(seconds=1))
    lw0 = day0 - timedelta(days=7)
    last_week = _hourly_in(db, lw0, lw0 + timedelta(days=1))   # cung thu tuan truoc, ca ngay (so tren bieu do)
    has_last_week = any(last_week)
    profile, days = _hourly_profile(db, now)
    forecast = []
    ratio = None
    if profile:
        elapsed = sum(profile[:now.hour]) + profile[now.hour] * (now.minute / 60)
        so_far = sum(today[:now.hour + 1])
        ratio = round(so_far / elapsed, 2) if elapsed >= 5 else 1.0
        ratio = max(0.3, min(3.0, ratio))
        for h in range(24):
            forecast.append({"hour": h, "actual": today[h] if h <= now.hour else None,
                             "usual": profile[h], "expected": round(profile[h] * ratio, 1),
                             "last_week": last_week[h] if has_last_week else None})
        rest = [f for f in forecast if f["hour"] > now.hour]
        peak = max(rest, key=lambda f: f["expected"]) if rest and max(f["expected"] for f in rest) > 0 else None
    else:
        peak = None
    staffing = staffing_windows(forecast, now.hour, cap)
    lw_same = sum(last_week[:now.hour]) + round(last_week[now.hour] * now.minute / 60) if has_last_week else None
    today_so_far = sum(today[:now.hour + 1])
    return {
        "now": now.isoformat(timespec="seconds"), "onbridge": onbridge, "capacity": cap,
        "in_per_min": round(in_rate, 1), "out_per_min": round(out_rate, 1), "net_per_min": round(net, 1),
        "trend": trend, "minutes_to_full": minutes_to_full,
        "wait_minutes": wait, "wait_label": wait_bucket(wait), "wait_label_en": wait_bucket_en(wait),
        "forecast": forecast, "history_days": days, "today_vs_usual": ratio,
        "expected_peak": {"hour": peak["hour"], "entries": peak["expected"]} if peak else None,
        "expected_rest_of_day": round(sum(f["expected"] for f in forecast if f["hour"] > now.hour), 0) if forecast else None,
        "today_so_far": today_so_far,
        "last_week_same_time": lw_same,
        "vs_last_week_pct": _pct_change(today_so_far, lw_same) if lw_same else None,
        "staffing": staffing,
    }


def staffing_windows(forecast, now_hour: int, capacity: int):
    """Khung gio CON LAI trong ngay nen TANG NGUOI soat ve / dieu tiet (C8).
    Gio "dong" = du bao >= 70% gio dong nhat con lai VA >= suc chua cau (1 gio co it nhat 1 luot day cau).
    Cac gio dong lien nhau gop thanh 1 khung. Tra ve [{from, to, entries, level}]."""
    rest = [f for f in forecast or [] if f["hour"] > now_hour]
    if not rest:
        return []
    top = max(f["expected"] for f in rest)
    if top <= 0:
        return []
    busy = [f for f in rest if f["expected"] >= max(top * 0.7, capacity)]
    out = []
    for f in busy:
        if out and out[-1]["to"] == f["hour"]:
            out[-1]["to"] = f["hour"] + 1
            out[-1]["entries"] += f["expected"]
        else:
            out.append({"from": f["hour"], "to": f["hour"] + 1, "entries": f["expected"]})
    for w in out:
        w["entries"] = round(w["entries"])
        per_hour = w["entries"] / (w["to"] - w["from"])
        w["level"] = "cao" if per_hour >= capacity * 3 else "vừa"
    return out


def staffing_text(windows) -> str:
    if not windows:
        return ""
    parts = [f"{w['from']}h–{w['to']}h (~{w['entries']} lượt{', rất đông' if w['level'] == 'cao' else ''})" for w in windows]
    return "Nên tăng người soát vé và điều tiết: " + "; ".join(parts) + "."


def _pct_change(a, b):
    return round((a - b) / b * 100) if b else None


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    """Cac cau nhan dinh {tone, title, text}. tone: up | down | warn | info."""
    from .alerts import Incident
    from .counting import FacadePass

    now = local_now()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    items = []

    n_today = sum(_hourly_in(db, day0, now + timedelta(seconds=1)))
    lw0 = day0 - timedelta(days=7)
    n_lw = sum(_hourly_in(db, lw0, lw0 + (now - day0)))
    ch = _pct_change(n_today, n_lw)
    if n_today or n_lw:
        if ch is None:
            items.append({"tone": "info", "title": "Lượt khách hôm nay",
                          "text": f"{n_today} lượt vào cầu tính đến {now:%H:%M}. Chưa có dữ liệu cùng kỳ tuần trước để so sánh."})
        else:
            items.append({"tone": "up" if ch >= 0 else "down", "title": "So với tuần trước",
                          "text": f"{n_today} lượt vào tính đến {now:%H:%M}, "
                                  f"{'nhiều' if ch >= 0 else 'ít'} hơn {abs(ch)}% so với cùng giờ {['Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy', 'Chủ nhật'][now.weekday()]} tuần trước ({n_lw} lượt)."})

    lv = live(db)
    if lv["expected_peak"] and lv["expected_peak"]["entries"] >= 1:
        p = lv["expected_peak"]
        items.append({"tone": "warn" if p["entries"] >= lv["capacity"] * 3 else "info", "title": "Dự báo cao điểm",
                      "text": f"Khung {p['hour']}h–{p['hour'] + 1}h dự kiến đông nhất phần còn lại của ngày, khoảng "
                              f"{p['entries']:.0f} lượt vào. Nên bố trí thêm người điều tiết trước {p['hour']}h."})
    if lv["staffing"]:
        items.append({"tone": "warn" if any(w["level"] == "cao" for w in lv["staffing"]) else "info",
                      "title": "Lịch tăng người", "text": staffing_text(lv["staffing"])})
    if lv["minutes_to_full"] is not None and lv["minutes_to_full"] <= 10:
        items.append({"tone": "warn", "title": "Cầu sắp đầy",
                      "text": f"Khách vào nhanh hơn khách ra {str(lv['net_per_min']).replace('.', ',')} người/phút; với tốc độ này cầu sẽ chạm "
                              f"sức chứa sau khoảng {lv['minutes_to_full']:.0f} phút."})

    s_utc, e_utc = local_day_range_utc(now - timedelta(days=6), now)
    from ..sqlagg import group_counts
    from ..timeutil import LOCAL_UTC_OFFSET
    origin_days = group_counts(db, VisitEvent.timestamp,
                               [VisitEvent.timestamp >= s_utc, VisitEvent.timestamp < e_utc,
                                VisitEvent.origin.isnot(None)],
                               parts=("day",), offset=LOCAL_UTC_OFFSET, extra=(VisitEvent.origin,))
    n_visits = sum(n for _, _, n in origin_days)
    if n_visits >= 20:
        today_s = now.strftime("%Y-%m-%d")
        n_today_v = sum(n for d, _, n in origin_days if d == today_s)
        week_share = sum(n for _, o, n in origin_days if o == "Nuoc ngoai") / n_visits * 100
        text = f"Khách quốc tế (ước lượng) chiếm {week_share:.0f}% lượt khách 7 ngày qua"
        if n_today_v >= 10:
            today_share = sum(n for d, o, n in origin_days if d == today_s and o == "Nuoc ngoai") / n_today_v * 100
            text += f"; hôm nay {today_share:.0f}%"
        items.append({"tone": "info", "title": "Cơ cấu khách", "text": text + "."})

    inc_today = db.query(Incident).filter(Incident.opened_at >= local_day_range_utc(now, now)[0]).all()
    inc_week = db.query(Incident).filter(Incident.opened_at >= s_utc).count()
    if inc_today:
        slow = [i for i in inc_today if i.acked_at and (i.acked_at - i.opened_at).total_seconds() > 180]
        unacked = [i for i in inc_today if not i.acked_at]
        text = f"{len(inc_today)} sự cố quá tải hôm nay (7 ngày qua: {inc_week})."
        if slow or unacked:
            text += f" {len(slow)} sự cố xử lý chậm hơn 3 phút, {len(unacked)} chưa được xác nhận."
        items.append({"tone": "warn", "title": "Sự cố", "text": text})
    elif inc_week == 0 and n_today:
        items.append({"tone": "up", "title": "An toàn", "text": "Không có sự cố quá tải nào trong 7 ngày qua."})

    facade = db.query(FacadePass).filter(FacadePass.timestamp >= local_day_range_utc(now, now)[0]).count()
    if facade and n_today:
        conv = n_today / (n_today + facade) * 100
        items.append({"tone": "info", "title": "Mặt tiền và lên cầu",
                      "text": f"{facade} lượt đi ngang mặt tiền hôm nay; {conv:.0f}% người đến khu vực cầu đã lên cầu."})
    if not items:
        items.append({"tone": "info", "title": "Chưa đủ dữ liệu",
                      "text": "Hệ thống sẽ đưa ra nhận định khi camera ghi nhận lượt khách."})
    return {"generated_at": now.isoformat(timespec="seconds"), "items": items}
