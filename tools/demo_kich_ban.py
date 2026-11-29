"""
tools/demo_kich_ban.py  —  Kich ban DEMO: cau len Vang, len Do, sinh su co roi tu het (khong can camera that)
=============================================================================================================
CONG CU TRINH DIEN, khong phai chuc nang cua he thong. Gia lap dung nhung gi 2 camera chan cau gui len:
  - luot qua vach (POST /bridge/crossing)  -> so nguoi tren cau tang / giam
  - muc canh bao cua camera 1 (POST /occupancy) -> Tong quan, bang LED doi mau
  - nhip tim 2 camera (POST /bridge/heartbeat) -> trang Camera bao "dang hoat dong"
  - CRITICAL_ALERT / CRITICAL_CLEARED (POST /system_events) -> mo / tu dong dong su co

CHAY (backend phai chay truoc, tu THU MUC GOC Cap2/). NEN dung CSDL thu nghiem, vi script ghi du lieu that:
    python tools/demo_kich_ban.py                      # 14 -> Vang -> Do (giu 40 giay) -> ve 8 nguoi
    python tools/demo_kich_ban.py --giu-do 90          # giu muc Do 90 giay de kip bam "Da xu ly"
    python tools/demo_kich_ban.py --khong-ha           # dung o muc Do, khong tu het qua tai
    python tools/demo_kich_ban.py --nhanh              # moi buoc 1 giay (mac dinh 3 giay)
Nhan Ctrl+C de dung bat cu luc nao. Chay --ha de dua cau ve trang thai binh thuong.
"""

import argparse
import os
import time

import requests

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


def level_of(n: int, warn: int, cap: int) -> str:
    return "CRITICAL" if n > cap else "WARNING" if n >= warn else "OK"


def step_to(target: int, warn: int, cap: int, delay: float, critical_open: list):
    """Doi so nguoi tren cau tung nguoi mot toi target; gui muc canh bao sau moi buoc."""
    n = onbridge()
    while n != target:
        direction = "in" if target > n else "out"
        cam = 1 if (n % 2 == 0) else 2
        n = post("/bridge/crossing", {"camera_id": cam, "direction": direction}).get("onbridge", n + (1 if direction == "in" else -1))
        lvl = level_of(n, warn, cap)
        post("/occupancy", {"count": n, "status": lvl})
        heartbeat()
        if lvl == "CRITICAL" and not critical_open[0]:
            post("/system_events", {"event_type": "CRITICAL_ALERT", "count": n, "camera_id": 1,
                                    "message": f"[SmartCau AI] Cảnh báo Đỏ: {n} người trên cầu (demo)"})
            critical_open[0] = True
        if lvl != "CRITICAL" and critical_open[0]:
            post("/system_events", {"event_type": "CRITICAL_CLEARED", "count": n, "camera_id": 1,
                                    "message": f"[SmartCau AI] Hết quá tải: còn {n} người (demo)"})
            critical_open[0] = False
        print(f"  {n:>3} người · {lvl}")
        time.sleep(delay)


def hold(seconds: float, warn: int, cap: int):
    """Giu nguyen muc hien tai (gui lai muc + nhip tim moi 5 giay de du lieu khong bi coi la cu)."""
    end = time.time() + seconds
    while time.time() < end:
        n = onbridge()
        post("/occupancy", {"count": n, "status": level_of(n, warn, cap)})
        heartbeat()
        time.sleep(min(5, max(0.5, end - time.time())))


def main():
    ap = argparse.ArgumentParser(description="Kịch bản demo Vàng → Đỏ → bình thường")
    ap.add_argument("--bat-dau", type=int, default=14, help="số người lúc bắt đầu (mặc định 14)")
    ap.add_argument("--dinh", type=int, default=None, help="số người cao nhất (mặc định sức chứa + 3)")
    ap.add_argument("--giu-do", type=float, default=40, help="giữ mức Đỏ bao nhiêu giây (mặc định 40)")
    ap.add_argument("--ket-thuc", type=int, default=8, help="số người lúc kết thúc (mặc định 8)")
    ap.add_argument("--khong-ha", action="store_true", help="dừng ở mức Đỏ, không tự hết quá tải")
    ap.add_argument("--ha", action="store_true", help="chỉ đưa cầu về số người --ket-thuc")
    ap.add_argument("--nhanh", action="store_true", help="mỗi bước 1 giây thay vì 3 giây")
    a = ap.parse_args()

    cfg = requests.get(f"{API_BASE}/config", timeout=10).json()
    cap, warn = int(cfg["alert_threshold"]), int(cfg["warning_threshold"])
    peak = a.dinh or cap + 3
    delay = 1.0 if a.nhanh else 3.0
    critical_open = [False]
    print(f"Sức chứa {cap} · Vàng từ {warn} · máy chủ {API_BASE}")
    try:
        if a.ha:
            step_to(a.ket_thuc, warn, cap, delay, critical_open)
            return
        print(f"1) Đưa cầu về {a.bat_dau} người"); step_to(a.bat_dau, warn, cap, 0.3, critical_open)
        hold(4, warn, cap)
        print(f"2) Khách đến dần tới {peak} người (Vàng rồi Đỏ)"); step_to(peak, warn, cap, delay, critical_open)
        if a.khong_ha:
            print("Giữ mức Đỏ. Nhấn Ctrl+C để dừng, sau đó chạy:  python tools/demo_kich_ban.py --ha")
            while True:
                hold(30, warn, cap)
        print(f"3) Giữ mức Đỏ {a.giu_do:.0f} giây · mở trang Trực ca để bấm Đã xử lý"); hold(a.giu_do, warn, cap)
        print(f"4) Khách ra dần còn {a.ket_thuc} người (sự cố tự đóng)"); step_to(a.ket_thuc, warn, cap, delay, critical_open)
        hold(4, warn, cap)
        print("Xong.")
    except KeyboardInterrupt:
        print("\nĐã dừng.")
    except requests.RequestException as e:
        print(f"Không gọi được máy chủ {API_BASE}: {e}")


if __name__ == "__main__":
    main()
