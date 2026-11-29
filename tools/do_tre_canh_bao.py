"""Đo độ trễ cảnh báo Đỏ sau khi đủ điều kiện quá tải (NFR-01).

Chạy backend với dữ liệu thử nghiệm và camera 1 hướng vào chỗ trống.
Cấu hình một người nhận Telegram thử nghiệm có bật tin Đỏ. Chạy từ gốc repo:
    python tools/do_tre_canh_bao.py --trials 20 --out do_tre_canh_bao.csv

Mốc đo là lúc gửi lượt làm vượt sức chứa cộng 15 giây. Script ghi thời gian
tới lúc đọc thấy sự kiện qua API và tới lúc người đo bấm Enter khi thấy tin.
Mỗi lần đo tạo lượt qua cầu và có thể gửi cảnh báo thật đến người nhận đã đặt.
"""

import argparse
import csv
import os
import statistics
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from queue import Empty, Queue

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.crowd_counter import CameraThresholds

RED_EVENT = "CRITICAL_ALERT"
CLEARED_EVENT = "CRITICAL_CLEARED"
RED_AFTER = CameraThresholds().red_hold_sec
MAX_DELAY = 10.0
WAIT_SECONDS = 60.0
POLL_SECONDS = 0.2
FIELDS = ("lan", "tre_he_thong_s", "tre_dien_thoai_s", "dat", "ghi_chu")


class BridgeAPI:
    def __init__(self, session, base):
        self.session = session
        self.base = base.rstrip("/")

    def request(self, method, path, **kwargs):
        response = self.session.request(method, f"{self.base}{path}", timeout=5, **kwargs)
        response.raise_for_status()
        return response.json()

    def get(self, path, **params):
        return self.request("GET", path, params=params)

    def cross(self, direction):
        return self.request("POST", "/bridge/crossing", json={"camera_id": 1, "direction": direction})

    def event_id(self, kind, count=None):
        rows = self.get("/system_events", event_type=kind, limit=10)
        return max((row["id"] for row in rows if row["camera_id"] == 1
                    and (count is None or row["count"] == count)), default=0)


def check_ready(api):
    health = api.get("/health")
    if health["api_key_required"] and not api.session.headers.get("X-API-Key"):
        raise RuntimeError("Backend yêu cầu khóa camera. Đặt SMARTCAU_API_KEY trong terminal chạy script.")
    cameras = api.get("/bridge/cameras")
    camera = next((row for row in cameras if row["camera_id"] == 1), None)
    if not camera or not camera["online"] or not camera["sends_alerts"]:
        raise RuntimeError("Chạy camera 1 với cảnh báo bật và đợi backend nhận nhịp tim.")


def check_count(state, expected):
    if state["num1"] != expected or state["num2"] != 0:
        raise RuntimeError(f"Số người theo camera khác dự kiến ({state['num1']}, {state['num2']}). "
                           "Kiểm tra dữ liệu thử và đưa cầu về 0 trước khi đo lại.")


def record_enters(presses):
    for _ in sys.stdin:
        presses.put(time.monotonic())


def find_enter(presses, ready_at, deadline):
    while True:
        try:
            pressed_at = presses.get_nowait()
        except Empty:
            return None
        if ready_at <= pressed_at <= deadline:
            return pressed_at


def measure(api, presses, previous_red, count, started_at):
    ready_at = started_at + RED_AFTER
    deadline = started_at + WAIT_SECONDS
    seen_at = pressed_at = None
    while True:
        if seen_at is None and time.monotonic() < deadline:
            if api.event_id(RED_EVENT, count) > previous_red:
                now = time.monotonic()
                if now <= deadline:
                    seen_at = now
        if pressed_at is None:
            pressed_at = find_enter(presses, ready_at, deadline)
        if time.monotonic() >= deadline or (seen_at is not None and pressed_at is not None):
            return (seen_at - ready_at if seen_at is not None else None,
                    pressed_at - ready_at if pressed_at is not None else None)
        time.sleep(POLL_SECONDS)


@contextmanager
def simulate_overload(api, capacity):
    check_count(api.get("/bridge/state"), 0)
    if api.get("/incidents", status="open", limit=1):
        raise RuntimeError("Đang có sự cố mở. Chờ gỡ Đỏ trước khi bắt đầu lần đo.")
    previous_red = api.event_id(RED_EVENT)
    entered = 0
    target = capacity + 1
    try:
        for count in range(1, target + 1):
            if count == target:
                started_at = time.monotonic()
            state = api.cross("in")
            entered = count
            check_count(state, entered)
        yield previous_red, target, started_at
    finally:
        if entered:
            check_count(api.get("/bridge/state"), entered)
            for count in range(entered - 1, -1, -1):
                check_count(api.cross("out"), count)


def wait_for_clear(api, previous_clear):
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        if api.event_id(CLEARED_EVENT) > previous_clear:
            return True
        time.sleep(POLL_SECONDS)
    return False


def make_row(trial, system_delay, phone_delay):
    notes = []
    if system_delay is None:
        notes.append("Không thấy cảnh báo Đỏ mới từ camera 1")
    elif system_delay < 0:
        notes.append("API ghi nhận cảnh báo trước mốc đủ điều kiện")
    if phone_delay is None:
        notes.append("Hết giờ chờ xác nhận nhận tin Telegram")
    for delay in (system_delay, phone_delay):
        if delay is not None and delay > MAX_DELAY:
            notes.append("Vượt ngưỡng 10 giây")
            break
    return {"lan": trial,
            "tre_he_thong_s": None if system_delay is None else f"{system_delay:.3f}",
            "tre_dien_thoai_s": None if phone_delay is None else f"{phone_delay:.3f}",
            "dat": "Đạt" if not notes else "Không đạt",
            "ghi_chu": ". ".join(notes)}


def summarize(rows, path):
    passed = sum(row["dat"] == "Đạt" for row in rows)
    print(f"\nTỔNG KẾT {len(rows)} lần đo · Đạt {passed}/{len(rows)} (ngưỡng {MAX_DELAY:g} giây)")
    for field, title in (("tre_he_thong_s", "Hệ thống"), ("tre_dien_thoai_s", "Telegram")):
        values = [float(row[field]) for row in rows if row[field] is not None and float(row[field]) >= 0]
        if values:
            print(f"  {title}: trung bình {statistics.mean(values):.3f} s · lớn nhất {max(values):.3f} s "
                  f"({len(values)}/{len(rows)} mẫu hợp lệ)")
        else:
            print(f"  {title}: chưa có mẫu đo hợp lệ")
    print(f"  CSV: {path.resolve()}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Đo độ trễ cảnh báo Đỏ tới API và điện thoại.")
    parser.add_argument("--trials", type=int, default=20, help="Số lần đo (mặc định: 20)")
    parser.add_argument("--out", type=Path, default=Path("do_tre_canh_bao.csv"), help="Tệp CSV kết quả")
    parser.add_argument("--api", default=os.environ.get("SMARTCAU_API", "http://127.0.0.1:8000"),
                        help="Địa chỉ backend thử nghiệm")
    args = parser.parse_args(argv)
    if args.trials < 1:
        parser.error("--trials phải lớn hơn hoặc bằng 1")

    rows = []
    exit_code = 0
    try:
        with requests.Session() as session:
            key = os.environ.get("SMARTCAU_API_KEY")
            if key:
                session.headers["X-API-Key"] = key
            api = BridgeAPI(session, args.api)
            check_ready(api)
            presses = Queue()
            threading.Thread(target=record_enters, args=(presses,), daemon=True).start()
            with args.out.open("w", newline="", encoding="utf-8-sig") as file:
                writer = csv.DictWriter(file, fieldnames=FIELDS)
                writer.writeheader()
                for trial in range(1, args.trials + 1):
                    capacity = api.get("/config")["alert_threshold"]
                    previous_clear = api.event_id(CLEARED_EVENT)
                    print(f"\nLần {trial}/{args.trials} · Sức chứa {capacity}. "
                          "Bấm Enter ngay khi điện thoại nhận tin ĐỎ mới.", flush=True)
                    with simulate_overload(api, capacity) as (previous_red, count, started_at):
                        system_delay, phone_delay = measure(api, presses, previous_red, count, started_at)
                        row = make_row(trial, system_delay, phone_delay)
                        writer.writerow(row)
                        file.flush()
                        rows.append(row)
                    print(f"  Hệ thống: {row['tre_he_thong_s'] or '—'} s · "
                          f"Telegram: {row['tre_dien_thoai_s'] or '—'} s · {row['dat']}")
                    if row["ghi_chu"]:
                        print(f"  {row['ghi_chu']}")
                    if system_delay is None or not wait_for_clear(api, previous_clear):
                        raise RuntimeError("Dừng đo. Kiểm tra camera 1 và chờ hệ thống hết Đỏ trước khi chạy lại.")
    except KeyboardInterrupt:
        print("\nĐã dừng theo yêu cầu.")
        exit_code = 130
    except (OSError, RuntimeError, ValueError, KeyError, requests.RequestException) as error:
        print(f"\nLỗi: {error}", file=sys.stderr)
        exit_code = 1

    if rows:
        summarize(rows, args.out)
    return exit_code or (0 if all(row["dat"] == "Đạt" for row in rows) else 2)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
