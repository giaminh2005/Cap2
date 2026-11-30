"""
ai_engine/camera_health.py  —  Phat hien camera BI CHE / mat hinh (NFR-03, UAT-02)
====================================================================================
Khi ong kinh bi che (tay, giay, tui ni long) hoac camera tra ve hinh den, cv2 van doc
duoc khung hinh -> truoc day he thong KHONG bao mat tin hieu. Lop nay xet do tuong phan
cua anh thu nho: anh gan nhu mot mau (do lech chuan diem anh rat thap) lien tuc
``lost_after`` giay -> coi la mat tin hieu; hinh co lai binh thuong lien tuc
``restore_after`` giay -> camera hoat dong lai.

    watch = BlindWatch()
    kind = watch.update(frame, time.time())   # None | "LOST" | "RESTORED"
"""

import cv2
import numpy as np

BLIND_STD = 10.0       # do lech chuan muc xam (0-255) duoi muc nay = anh gan nhu 1 mau
LOST_AFTER_SEC = 10.0  # che lien tuc 10 giay -> bao (UAT-02 yeu cau trong 30 giay)
RESTORE_AFTER_SEC = 3.0


def frame_is_blind(frame, std_limit: float = BLIND_STD) -> bool:
    if frame is None or frame.size == 0:
        return True
    small = cv2.resize(frame, (64, 36), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY) if small.ndim == 3 else small
    return float(np.std(gray)) < std_limit


class BlindWatch:
    def __init__(self, lost_after: float = LOST_AFTER_SEC, restore_after: float = RESTORE_AFTER_SEC,
                 std_limit: float = BLIND_STD):
        self.lost_after, self.restore_after, self.std_limit = lost_after, restore_after, std_limit
        self.lost = False
        self._since = None     # luc bat dau trang thai dang cho xac nhan

    def update(self, frame, now: float):
        blind = frame_is_blind(frame, self.std_limit)
        changing = blind != self.lost
        if not changing:
            self._since = None
            return None
        if self._since is None:
            self._since = now
        hold = self.lost_after if blind else self.restore_after
        if now - self._since >= hold:
            self.lost, self._since = blind, None
            return "LOST" if blind else "RESTORED"
        return None
