"""
tools/demo_kich_ban.py  —  Kich ban DEMO: cau len Vang, len Do, sinh su co roi tu het (khong can camera that)
=============================================================================================================
CONG CU TRINH DIEN, khong phai chuc nang cua he thong. Gia lap dung nhung gi 2 camera chan cau gui len:
  - luot qua vach (POST /bridge/crossing)  -> so nguoi tren cau tang / giam
  - muc canh bao cua camera 1 (POST /occupancy) -> Tong quan, bang LED doi mau
  - nhip tim 2 camera (POST /bridge/heartbeat) -> trang Camera bao "dang hoat dong"
  - WARNING / CRITICAL_ALERT / CRITICAL_CLEARED (POST /system_events) -> tin Vang, mo / tu dong dong su co
Muc canh bao tinh bang DUNG lop AlertLevelTracker cua camera (ai_engine/crowd_counter.py): Vang ngay khi
toi nguong, Do sau khi vuot suc chua LIEN TUC 15 giay, het Do sau 15 giay duoi nguong Vang, nhac lai 3 phut.
Dang chay camera 1 that (camera tu tinh muc) -> them --chi-luot: script chi gui luot qua vach.

CHAY (backend phai chay truoc, tu THU MUC GOC Cap2/). NEN dung CSDL thu nghiem, vi script ghi du lieu that:
    python tools/demo_kich_ban.py                      # 14 -> Vang -> Do (giu 40 giay) -> ve 8 nguoi
    python tools/demo_kich_ban.py --giu-do 90          # giu muc Do 90 giay de kip bam "Da xu ly"
    python tools/demo_kich_ban.py --khong-ha           # dung o muc Do, khong tu het qua tai
    python tools/demo_kich_ban.py --nhanh              # moi buoc 1 giay (mac dinh 3 giay)
    python tools/demo_kich_ban.py --chi-luot           # camera 1 that dang chay: chi gui luot vao / ra
Nhan Ctrl+C de dung bat cu luc nao. Chay --ha de dua cau ve trang thai binh thuong.
"""

import argparse
import os
import sys
import time

import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ai_engine"))
from crowd_counter import AlertLevelTracker, CameraThresholds  # noqa: E402

TICK_SEC = 0.5
TRACKER = None          # AlertLevelTracker (None = --chi-luot: camera 1 that tu tinh muc)
_prev = ["OK"]

API_BASE = os.environ.get("SMARTCAU_API", "http://127.0.0.1:8000")
API_KEY = os.environ.get("SMARTCAU_API_KEY", "")
HEADERS = {"X-API-Key": API_KEY} if API_KEY else {}


def post(path, payload):
    r = requests.post(f"{API_BASE}{path}", headers=HEADERS, json=payload, timeout=15)
    r.raise_for_status()
    return r.json()


def onbridge() -> int:
    return int(requests.get(f"{API_BASE}/bridge/state", timeout=10).json()["onbridge"])


def heartbeat():
    for cam in (1, 2):
        post("/bridge/heartbeat", {"camera_id": cam, "source": "demo", "fps": 8, "line": "demo",
                                   "sends_alerts": cam == 1, "demographics": False, "machine": "DEMO"})


def tick():
    """1 nhip cua 'camera 1 ao': doc so nguoi, tinh muc bang AlertLevelTracker, gui muc + su kien nhu camera that."""
    n = onbridge()
    if TRACKER is None:
        return n
    now = time.time()
    lvl = TRACKER.update(n, now)
    post("/occupancy", {"count": n, "status": lvl})
    kind = TRACKER.pop_notification(now)
    cap = TRACKER.thresholds.alert
    if kind == "CRITICAL":
        post("/system_events", {"event_type": "CRITICAL_ALERT", "count": n, "camera_id": 1,
                                "message": f"[SmartCau AI] Cảnh báo Đỏ: {n}/{cap} người trên cầu (giả lập)"})
    elif kind == "WARNING":
        post("/system_events", {"event_type": "WARNING", "count": n, "camera_id": 1,
                                "message": f"[SmartCau AI] Cảnh báo Vàng: {n}/{cap} người trên cầu (giả lập)"})
    if _prev[0] == "CRITICAL" and lvl != "CRITICAL":
        post("/system_events", {"event_type": "CRITICAL_CLEARED", "count": n, "camera_id": 1,
                                "message": f"[SmartCau AI] Hết quá tải: còn {n} người (giả lập)"})
    if lvl != _prev[0]:
        print(f"  -> mức {lvl}")
    _prev[0] = lvl
    return n


def wait(seconds: float):
    """Cho trong khi van gui muc + nhip tim (du lieu khong bi coi la cu, Do/het Do dem dung 15 giay)."""
    end, last_hb = time.time() + seconds, 0.0
    while True:
        if time.time() - last_hb >= 5:
            heartbeat()
            last_hb = time.time()
        tick()
        left = end - time.time()
        if left <= 0:
            return
        time.sleep(min(TICK_SEC, left))


def step_to(target: int, delay: float):
    """Doi so nguoi tren cau tung nguoi mot toi target."""
    n = onbridge()
    while n != target:
        direction = "in" if target > n else "out"
        cam = 1 if (n % 2 == 0) else 2
        n = post("/bridge/crossing", {"camera_id": cam, "direction": direction}).get("onbridge", n + (1 if direction == "in" else -1))
        print(f"  {n:>3} người")
        wait(delay)


def main():
    ap = argparse.ArgumentParser(description="Kịch bản demo Vàng → Đỏ → bình thường")
    ap.add_argument("--bat-dau", type=int, default=14, help="số người lúc bắt đầu (mặc định 14)")
    ap.add_argument("--dinh", type=int, default=None, help="số người cao nhất (mặc định sức chứa + 3)")
    ap.add_argument("--giu-do", type=float, default=40, help="giữ mức Đỏ bao nhiêu giây (mặc định 40)")
    ap.add_argument("--ket-thuc", type=int, default=8, help="số người lúc kết thúc (mặc định 8)")
    ap.add_argument("--khong-ha", action="store_true", help="dừng ở mức Đỏ, không tự hết quá tải")
    ap.add_argument("--ha", action="store_true", help="chỉ đưa cầu về số người --ket-thuc")
    ap.add_argument("--nhanh", action="store_true", help="mỗi bước 1 giây thay vì 3 giây")
    ap.add_argument("--chi-luot", action="store_true", help="camera 1 thật đang chạy: chỉ gửi lượt vào / ra")
    a = ap.parse_args()

    cfg = requests.get(f"{API_BASE}/config", timeout=10).json()
    cap, warn = int(cfg["alert_threshold"]), int(cfg["warning_threshold"])
    peak = a.dinh or cap + 3
    delay = 1.0 if a.nhanh else 3.0
    global TRACKER
    if not a.chi_luot:
        TRACKER = AlertLevelTracker(CameraThresholds.from_alert_threshold(cap))
    print(f"Sức chứa {cap} · Vàng từ {warn} · máy chủ {API_BASE}"
          + (" · chỉ gửi lượt (camera 1 tự tính mức)" if a.chi_luot else ""))
    try:
        if a.ha:
            step_to(a.ket_thuc, delay)
            opened = requests.get(f"{API_BASE}/incidents", params={"status": "open"}, timeout=10).json()
            if TRACKER is not None and opened and a.ket_thuc <= warn:
                print("  Chờ 15 giây dưới ngưỡng Vàng rồi đóng sự cố đang mở (lần chạy trước dừng ở mức Đỏ)")
                wait(15)
                post("/system_events", {"event_type": "CRITICAL_CLEARED", "count": onbridge(), "camera_id": 1,
                                        "message": "[SmartCau AI] Hết quá tải (giả lập)"})
            return
        print(f"1) Đưa cầu về {a.bat_dau} người"); step_to(a.bat_dau, 0.3)
        wait(4)
        print(f"2) Khách đến dần tới {peak} người (Vàng rồi Đỏ)"); step_to(peak, delay)
        if a.khong_ha:
            print("Giữ mức Đỏ. Nhấn Ctrl+C để dừng, sau đó chạy:  python tools/demo_kich_ban.py --ha")
            while True:
                wait(30)
        print(f"3) Giữ mức Đỏ {a.giu_do:.0f} giây · mở trang Trực ca để bấm Đã xử lý"); wait(a.giu_do)
        print(f"4) Khách ra dần còn {a.ket_thuc} người (sự cố tự đóng)"); step_to(a.ket_thuc, delay)
        wait(4)
        if TRACKER is not None and TRACKER.level == "CRITICAL":
            print("  Chờ đủ 15 giây dưới ngưỡng Vàng để hết Đỏ...")
            for _ in range(40):
                if TRACKER.level != "CRITICAL":
                    break
                wait(1)
        print("Xong.")
    except KeyboardInterrupt:
        print("\nĐã dừng.")
    except requests.RequestException as e:
        print(f"Không gọi được máy chủ {API_BASE}: {e}")


if __name__ == "__main__":
    main()
