"""
ai_engine/outbox.py  —  Hop thu cho: giu tam du lieu khi mat ket noi may chu roi GUI BU
======================================================================================
Truoc day camera gui that bai (may chu tat / rot Wi-Fi) la MAT luon luot qua vach va
ho so khach. Nay cac ban tin QUAN TRONG duoc giu lai (trong RAM + ghi ra tep, tat camera
van con), may chu song lai thi gui bu DUNG THU TU, kem `client_time` = luc camera ghi nhan
de may chu luu dung gio.

    Chi giu:   /bridge/crossing  /visit_events  /facade_pass   (du lieu thong ke)
    Khong giu: /occupancy /bridge/heartbeat /system_events     (chi co nghia luc do; gui bu
               canh bao cu se bao dong nham tren Telegram)

Tep: ai_engine/outbox/cam<ID>.jsonl  (toi da MAX_ITEMS ban tin, day thi bo ban cu nhat).
"""

import json
import os
import threading
from collections import deque
from datetime import datetime
from typing import Callable, Optional

KEEP_PATHS = ("/bridge/crossing", "/visit_events", "/facade_pass")
MAX_ITEMS = 20000
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outbox")

OFFLINE = object()     # ket qua gui: khong ket noi duoc may chu (khac voi may chu tra loi loi 4xx)


def utc_iso(dt: Optional[datetime] = None) -> str:
    return (dt or datetime.utcnow()).isoformat(timespec="seconds") + "Z"


class Outbox:
    def __init__(self, camera_id: int, folder: str = DIR, max_items: int = MAX_ITEMS):
        self.path = os.path.join(folder, f"cam{camera_id}.jsonl") if folder else None
        self.items = deque(maxlen=max_items)
        self.lock = threading.Lock()
        self.dropped = 0
        self._load()

    # ---------------------------------------------------------------- tep
    def _load(self):
        if not self.path or not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            self.items.append(json.loads(line))
                        except ValueError:
                            pass   # dong hong (tat may giua chung) -> bo
        except OSError as e:
            print(f"[OUTBOX] Không đọc được {self.path}: {e}")
        if self.items:
            print(f"[OUTBOX] Còn {len(self.items)} bản tin chưa gửi từ lần chạy trước, sẽ gửi bù khi có mạng.")

    def _save(self):
        if not self.path:
            return
        try:
            if not self.items:
                if os.path.exists(self.path):
                    os.remove(self.path)
                return
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                for it in self.items:
                    f.write(json.dumps(it, ensure_ascii=False) + "\n")
            os.replace(tmp, self.path)
        except OSError as e:
            print(f"[OUTBOX] Không ghi được {self.path}: {e}")

    # ---------------------------------------------------------------- dung
    def __len__(self):
        return len(self.items)

    @staticmethod
    def keeps(path: str) -> bool:
        return path in KEEP_PATHS

    def add(self, path: str, payload: dict, when: Optional[str] = None):
        with self.lock:
            if len(self.items) == self.items.maxlen:
                self.dropped += 1
            it = {"path": path, "payload": payload, "t": when or utc_iso()}
            self.items.append(it)
            if self.path:                      # ghi noi them 1 dong (nhanh); viet lai ca tep chi khi gui bu xong
                try:
                    os.makedirs(os.path.dirname(self.path), exist_ok=True)
                    with open(self.path, "a", encoding="utf-8") as f:
                        f.write(json.dumps(it, ensure_ascii=False) + "\n")
                except OSError as e:
                    print(f"[OUTBOX] Không ghi được {self.path}: {e}")

    def flush(self, send: Callable[[str, dict], object], limit: int = 200) -> int:
        """Gui bu toi da `limit` ban tin theo dung thu tu. Dung lai ngay khi mat ket noi.
        Ban tin bi may chu TU CHOI (4xx) thi bo, tranh ket mai. Tra ve so ban tin da xu ly."""
        done = 0
        while done < limit:
            with self.lock:
                if not self.items:
                    break
                it = self.items[0]
            res = send(it["path"], {**it["payload"], "client_time": it["t"]})
            if res is OFFLINE:
                break
            with self.lock:
                if self.items and self.items[0] is it:
                    self.items.popleft()
            done += 1
        if done:
            with self.lock:
                self._save()
        return done
