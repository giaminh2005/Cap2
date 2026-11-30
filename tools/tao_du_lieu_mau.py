"""
tools/tao_du_lieu_mau.py  —  Nap du lieu mau ~1 thang de thu Du bao, Bao cao, Telegram
=====================================================================================
Tao du lieu GIA LAP cho N ngay gan nhat (mac dinh 30, khong tinh hom nay tru khi them --hom-nay) theo nhip that cua
Chua Cau: dong khach buoi sang va chieu, toi den long, cuoi tuan dong hon, thinh thoang ngay mua vang.

Ghi vao cac bang so lieu:
    bridge_crossings (luot vao / ra)   visit_events (gioi tinh, tuoi, nguon khach)
    occupancy_snapshots (so nguoi)     facade_passes (luot qua mat tien)
    system_events + incidents (canh bao Vang / Do, su co tu dong dong)   ticket_counts (so ve)
KHONG dong vao: tai khoan, phien dang nhap, nhat ky, nguoi nhan, cau hinh, trang thai cau hom nay.

An toan:
  - Mac dinh chi XEM TRUOC (khong ghi gi). Them --ghi moi ghi.
  - Bo qua ngay da co du lieu that (camera da gui) va ngay da nap mau truoc do.
  - Moi dong mau co dau rieng (track_id >= 900000000, ghi chu "Du lieu mau"), --xoa go sach.

CHAY tu THU MUC GOC Cap2/ (dung CSDL trong .env, giong backend):
    python tools/tao_du_lieu_mau.py                  # xem truoc
    python tools/tao_du_lieu_mau.py --ghi            # nap 30 ngay
    python tools/tao_du_lieu_mau.py --ngay 45 --ghi  # nap 45 ngay
    python tools/tao_du_lieu_mau.py --ghi --hom-nay  # them hom nay den gio hien tai (xem du bao khi chua co camera)
    python tools/tao_du_lieu_mau.py --xoa            # go du lieu mau da nap
"""

import argparse
import math
import os
import random
import sys
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

SAMPLE_TRACK_BASE = 900_000_000           # track_id cua luot / ho so mau (camera that khong bao gio dat toi)
MARK = "Dữ liệu mẫu"                      # ghi chu su co / su kien mau
TICKET_BY = "du_lieu_mau"                 # nguoi nhap so ve mau

# He so theo thu (T2..CN) va theo gio (7h..21h): sang 9-10h va chieu 16-18h dong, toi 19-20h den long
WEEKDAY_FACTOR = [0.85, 0.80, 0.85, 0.90, 1.00, 1.35, 1.30]
HOUR_WEIGHT = {7: 0.5, 8: 0.9, 9: 1.3, 10: 1.4, 11: 1.1, 12: 0.7, 13: 0.6, 14: 0.8, 15: 1.0, 16: 1.2,
               17: 1.3, 18: 1.1, 19: 1.2, 20: 1.1, 21: 0.6}
AGE_RANGES = [("0-12", 6, 0.06), ("13-17", 15, 0.05), ("18-24", 21, 0.20), ("25-34", 29, 0.27),
              ("35-44", 39, 0.18), ("45-54", 49, 0.11), ("55-64", 59, 0.08), ("65-69", 67, 0.03),
              ("70+", 72, 0.02)]
SNAPSHOT_SEC = 60
WD = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]


def _hm(s, default):
    try:
        h, m = (s or default).split(":")
        return int(h), int(m)
    except ValueError:
        h, m = default.split(":")
        return int(h), int(m)


def _poisson(rng, lam):
    if lam < 30:
        L, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= rng.random()
            if p <= L:
                return k
            k += 1
    return max(0, int(round(rng.gauss(lam, math.sqrt(lam)))))


def _pick_age(rng):
    r, acc = rng.random(), 0.0
    for label, mid, p in AGE_RANGES:
        acc += p
        if r <= acc:
            lo = {"0-12": 3, "70+": 70}.get(label, mid - 4)
            return label, max(1, int(rng.gauss(mid, 2.5)) if label not in ("0-12", "70+") else rng.randint(lo, lo + 8))
    return "25-34", 29


def plan_day(day, rng, base, cap, open_hm, close_hm, offset, until=None):
    """Sinh du lieu 1 ngay (gio dia phuong). until: chi giu den moc nay (hom nay, den gio hien tai).
    Tra ve dict cac danh sach dong de chen."""
    open_t = day.replace(hour=open_hm[0], minute=open_hm[1])
    close_t = day.replace(hour=close_hm[0], minute=close_hm[1])
    rainy = rng.random() < 0.1
    total = base * WEEKDAY_FACTOR[day.weekday()] * rng.uniform(0.88, 1.12) * (0.6 if rainy else 1.0)
    wsum = sum(HOUR_WEIGHT.get(h, 0.4) for h in range(open_hm[0], close_hm[0] + 1))
    arrivals = []
    for h in range(open_hm[0], close_hm[0] + 1):
        start = max(open_t, day.replace(hour=h))
        end = min(close_t, day.replace(hour=h) + timedelta(hours=1))
        if end <= start:
            continue
        frac = (end - start).total_seconds() / 3600
        n = _poisson(rng, total * HOUR_WEIGHT.get(h, 0.4) / wsum * frac)
        span = (end - start).total_seconds()
        arrivals += [start + timedelta(seconds=rng.uniform(0, span)) for _ in range(n)]
    arrivals.sort()

    events = []                                     # (local time, direction, camera, track)
    for i, t in enumerate(arrivals):
        tid = SAMPLE_TRACK_BASE + day.toordinal() % 1000 * 100000 + i
        stay = min(15 * 60, max(60, rng.lognormvariate(math.log(240), 0.45)))
        events.append((t, "in", rng.choice((1, 2)), tid))
        events.append((min(t + timedelta(seconds=stay), close_t + timedelta(minutes=10)), "out",
                       rng.choice((1, 2)), tid + 50000))
    events.sort(key=lambda e: (e[0], e[1] == "in"))

    crossings, onb = [], 0
    for t, d, cam, tid in events:
        onb = onb + 1 if d == "in" else max(0, onb - 1)
        crossings.append(dict(timestamp=t - offset, local_time=t, camera_id=cam, direction=d,
                              track_id=tid, onbridge_after=onb))

    visits = []
    for c in crossings:
        if c["direction"] != "in":
            continue
        ts = c["timestamp"] + timedelta(seconds=rng.uniform(1.5, 5))
        if rng.random() < 0.12:
            visits.append(dict(track_id=c["track_id"], timestamp=ts, age=None, age_range="Khong ro", gender=None,
                               origin=None, camera_id=c["camera_id"]))
            continue
        label, age = _pick_age(rng)
        origin = None if rng.random() < 0.05 else ("Trong nuoc" if rng.random() < 0.45 else "Nuoc ngoai")
        visits.append(dict(track_id=c["track_id"], timestamp=ts, age=age, age_range=label,
                           gender="Woman" if rng.random() < 0.54 else "Man", origin=origin,
                           camera_id=c["camera_id"]))

    warn = min(cap, max(1, round(cap * 0.75)))
    snaps, sys_events, incidents = [], [], []
    j, count, level, last_warn, inc = 0, 0, "OK", None, None
    t = open_t
    end_snap = close_t + timedelta(minutes=15)
    while t <= end_snap:
        while j < len(crossings) and crossings[j]["local_time"] <= t:
            count = crossings[j]["onbridge_after"]
            j += 1
        new = "CRITICAL" if count > cap else "WARNING" if count >= warn else "OK"
        utc = t - offset
        if new == "CRITICAL" and level != "CRITICAL":
            sys_events.append(dict(timestamp=utc, event_type="CRITICAL_ALERT", count=count, camera_id=1,
                                   message=f"[{MARK}] Quá tải: {count} người trên cầu"))
            inc = dict(opened_at=utc, peak_count=count, alert_count=1, note=MARK, false_alarm=False,
                       acked_at=None, acked_by=None, closed_at=None, close_reason=None, closed_by=None)
            if rng.random() < 0.8:
                inc["acked_at"] = utc + timedelta(seconds=rng.randint(40, 200))
                inc["acked_by"] = MARK
            incidents.append(inc)
        elif new == "CRITICAL" and inc is not None:
            inc["peak_count"] = max(inc["peak_count"], count)
        if level == "CRITICAL" and new != "CRITICAL":
            sys_events.append(dict(timestamp=utc, event_type="CRITICAL_CLEARED", count=count, camera_id=1,
                                   message=f"[{MARK}] Hết quá tải"))
            if inc is not None:
                inc.update(closed_at=utc, close_reason="auto", closed_by="hệ thống")
                if inc["acked_at"] and inc["acked_at"] > utc:
                    inc["acked_at"] = utc
            inc = None
        if new == "WARNING" and level == "OK" and (last_warn is None or (t - last_warn).total_seconds() > 600):
            sys_events.append(dict(timestamp=utc, event_type="WARNING", count=count, camera_id=1,
                                   message=f"[{MARK}] Cảnh báo Vàng: {count} người"))
            last_warn = t
        level = new
        snaps.append(dict(timestamp=utc, count=count, status=new))
        t += timedelta(seconds=SNAPSHOT_SEC)
    if inc is not None and inc["closed_at"] is None:
        inc.update(closed_at=end_snap - offset, close_reason="auto", closed_by="hệ thống")

    n_in = len(arrivals)
    facade = [dict(timestamp=a - offset + timedelta(seconds=rng.uniform(-120, -10)), camera_id=1)
              for a in arrivals if rng.random() < 0.55]
    facade += [dict(timestamp=open_t - offset + timedelta(seconds=rng.uniform(0, (close_t - open_t).total_seconds())),
                    camera_id=1) for _ in range(int(n_in * 0.15))]   # khach di ngang khong len cau
    tickets = [dict(date=day.strftime("%Y-%m-%d"), hour=None, ticket_count=round(n_in * rng.uniform(0.88, 0.97)),
                    entered_by=TICKET_BY, created_at=close_t - offset + timedelta(minutes=20))]
    out = dict(crossings=crossings, visits=visits, snaps=snaps, sys_events=sys_events, incidents=incidents,
               facade=facade, tickets=tickets, rainy=rainy)
    if until is not None:                     # hom nay: bo phan sau gio hien tai, khong nhap so ve
        cut = until - offset
        for key, col in (("crossings", "timestamp"), ("visits", "timestamp"), ("snaps", "timestamp"),
                         ("sys_events", "timestamp"), ("facade", "timestamp"), ("incidents", "opened_at")):
            out[key] = [r for r in out[key] if r[col] <= cut]
        for inc in out["incidents"]:          # su co chua het tai gio hien tai -> coi nhu da dong (khong bao dong gia)
            if inc["closed_at"] is None or inc["closed_at"] > cut:
                inc.update(closed_at=cut, close_reason="auto", closed_by="hệ thống")
            if inc["acked_at"] and inc["acked_at"] > cut:
                inc["acked_at"], inc["acked_by"] = None, None
        out["tickets"] = []
    return out


def _models():
    from backend.models import OccupancySnapshot, SystemConfig, SystemEvent, VisitEvent
    from backend.routers.alerts import Incident
    from backend.routers.bridge import BridgeCrossing
    from backend.routers.counting import FacadePass
    from backend.routers.tickets import TicketCount
    return dict(crossings=BridgeCrossing, visits=VisitEvent, snaps=OccupancySnapshot, sys_events=SystemEvent,
                incidents=Incident, facade=FacadePass, tickets=TicketCount, config=SystemConfig)


def _db_label(url: str) -> str:
    if url.startswith("sqlite"):
        return "SQLite " + url.split("///", 1)[-1]
    host = url.split("@", 1)[-1].split("/", 1)[0]
    return f"{url.split(':', 1)[0]} trên {host}"


def day_has_real_data(db, M, day, offset):
    from sqlalchemy import or_
    s, e = day, day + timedelta(days=1)
    C = M["crossings"]
    real = db.query(C.id).filter(C.local_time >= s, C.local_time < e,
                                 or_(C.track_id.is_(None), C.track_id < SAMPLE_TRACK_BASE)).first()
    sample = db.query(C.id).filter(C.local_time >= s, C.local_time < e, C.track_id >= SAMPLE_TRACK_BASE).first()
    V = M["visits"]
    real_v = db.query(V.id).filter(V.timestamp >= s - offset, V.timestamp < e - offset,
                                   or_(V.track_id.is_(None), V.track_id < SAMPLE_TRACK_BASE)).first()
    return bool(real or real_v), bool(sample)


def seed(days: int, write: bool, seed_value: int, base: int, today_too: bool = False, Session=None):
    from backend.database import DATABASE_URL, SessionLocal, ensure_schema
    from backend.timeutil import LOCAL_UTC_OFFSET, local_now
    M = _models()
    Session = Session or SessionLocal
    print(f"CSDL: {_db_label(str(Session.kw.get('bind').url) if Session.kw.get('bind') is not None else DATABASE_URL)}")
    db = Session()
    if write:
        ensure_schema(db.get_bind())
    try:
        cfg = db.query(M["config"]).filter(M["config"].id == 1).first()
        cap = (cfg.alert_threshold if cfg and cfg.alert_threshold else 20)
        open_hm = _hm(cfg.open_time if cfg else None, "07:00")
        close_hm = _hm(cfg.close_time if cfg else None, "21:30")
        print(f"Sức chứa {cap} người · mở cửa {open_hm[0]:02d}:{open_hm[1]:02d}–{close_hm[0]:02d}:{close_hm[1]:02d} "
              f"(đọc từ Cấu hình, không sửa)")
        today = local_now().replace(hour=0, minute=0, second=0, microsecond=0)

        totals = {k: 0 for k in ("crossings", "visits", "snaps", "sys_events", "incidents", "facade", "tickets")}
        skipped_real, skipped_sample, done = [], [], 0
        now = local_now().replace(microsecond=0)
        for k in range(days, -1 if today_too else 0, -1):
            day = today - timedelta(days=k)
            day_rng = random.Random(f"{seed_value}-{day:%Y%m%d}")
            real, sample = day_has_real_data(db, M, day, LOCAL_UTC_OFFSET)
            if real:
                skipped_real.append(day)
                continue
            if sample:
                skipped_sample.append(day)
                continue
            plan = plan_day(day, day_rng, base, cap, open_hm, close_hm, LOCAL_UTC_OFFSET, until=now if k == 0 else None)
            n_in = sum(1 for c in plan["crossings"] if c["direction"] == "in")
            print(f"  {WD[day.weekday()]} {day:%d/%m}: {n_in:5d} lượt vào · {len(plan['incidents'])} sự cố"
                  + (" · ngày mưa" if plan["rainy"] else "") + (f" · hôm nay, đến {now:%H:%M}" if k == 0 else ""))
            for key in totals:
                totals[key] += len(plan[key])
            if write:
                for key in totals:
                    if plan[key]:
                        db.execute(M[key].__table__.insert(), plan[key])
                db.commit()
            done += 1
        if skipped_real:
            print("Bỏ qua (đã có dữ liệu thật): " + ", ".join(f"{d:%d/%m}" for d in skipped_real))
        if skipped_sample:
            print("Bỏ qua (đã nạp mẫu trước đó): " + ", ".join(f"{d:%d/%m}" for d in skipped_sample))
        print(f"Tổng: {done} ngày · {totals['crossings']} lượt qua vạch · {totals['visits']} hồ sơ khách · "
              f"{totals['snaps']} mốc số người · {totals['facade']} lượt mặt tiền · {totals['incidents']} sự cố · "
              f"{totals['tickets']} ngày số vé")
        if not write:
            print("\nChỉ XEM TRƯỚC, chưa ghi gì. Chạy lại với --ghi để nạp.")
        else:
            print("\nĐã nạp xong. Mở web → Tổng quan / Báo cáo, hoặc Telegram /dubao để thử. Gỡ: --xoa")
        return totals, done
    finally:
        db.close()


def remove(yes: bool = False, Session=None):
    from sqlalchemy import func

    from backend.database import DATABASE_URL, SessionLocal
    from backend.timeutil import LOCAL_UTC_OFFSET
    M = _models()
    Session = Session or SessionLocal
    print(f"CSDL: {_db_label(str(Session.kw.get('bind').url) if Session.kw.get('bind') is not None else DATABASE_URL)}")
    db = Session()
    try:
        C = M["crossings"]
        days = sorted({t.date() for (t,) in db.query(C.local_time).filter(C.track_id >= SAMPLE_TRACK_BASE).all()})
        if not days:
            print("Không có dữ liệu mẫu nào.")
            return 0
        print(f"Dữ liệu mẫu của {len(days)} ngày: {days[0]:%d/%m/%Y} → {days[-1]:%d/%m/%Y}")
        if not yes and input("Gõ XOA để gỡ: ").strip().upper() != "XOA":
            print("Đã hủy.")
            return 0
        n = db.query(C).filter(C.track_id >= SAMPLE_TRACK_BASE).delete(synchronize_session=False)
        V = M["visits"]
        n += db.query(V).filter(V.track_id >= SAMPLE_TRACK_BASE).delete(synchronize_session=False)
        n += db.query(M["tickets"]).filter(M["tickets"].entered_by == TICKET_BY).delete(synchronize_session=False)
        n += db.query(M["incidents"]).filter(M["incidents"].note == MARK).delete(synchronize_session=False)
        S = M["sys_events"]
        n += db.query(S).filter(S.message.like(f"[{MARK}]%")).delete(synchronize_session=False)
        # so nguoi + mat tien khong co cot danh dau: xoa trong cac ngay mau (ngay mau khong co du lieu that)
        for d in days:
            s = datetime(d.year, d.month, d.day) - LOCAL_UTC_OFFSET
            e = s + timedelta(days=1)
            for key in ("snaps", "facade"):
                T = M[key]
                n += db.query(T).filter(T.timestamp >= s, T.timestamp < e).delete(synchronize_session=False)
        db.commit()
        left = db.query(func.count(C.id)).filter(C.track_id >= SAMPLE_TRACK_BASE).scalar()
        print(f"Đã gỡ {n} dòng dữ liệu mẫu." + (f" Còn {left} dòng?" if left else ""))
        return n
    finally:
        db.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Nạp dữ liệu mẫu N ngày gần nhất (không đụng tài khoản)")
    ap.add_argument("--ngay", type=int, default=30, help="Số ngày gần nhất cần nạp (mặc định 30, không tính hôm nay)")
    ap.add_argument("--ghi", action="store_true", help="Ghi thật vào CSDL (mặc định chỉ xem trước)")
    ap.add_argument("--xoa", action="store_true", help="Gỡ toàn bộ dữ liệu mẫu đã nạp")
    ap.add_argument("--hom-nay", action="store_true",
                    help="Nạp thêm hôm nay từ giờ mở cửa đến giờ hiện tại (để xem dự báo khi chưa chạy camera)")
    ap.add_argument("--luot-ngay", type=int, default=1700, help="Lượt vào trung bình 1 ngày thường (mặc định 1700)")
    ap.add_argument("--seed", type=int, default=50, help="Hạt giống ngẫu nhiên (cùng số = cùng dữ liệu)")
    ap.add_argument("--yes", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.xoa:
        remove(yes=a.yes)
        return
    seed(max(1, min(a.ngay, 120)), a.ghi, a.seed, a.luot_ngay, today_too=a.hom_nay)


if __name__ == "__main__":
    main()
