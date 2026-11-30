import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ai_engine"))

from camera_health import BlindWatch, frame_is_blind  # noqa: E402


def _scene():
    """Canh that: nen chuyen mau + vai vat the (nhieu ngau nhien thu nho se bi trung binh mat)."""
    img = np.tile(np.linspace(40, 220, 640, dtype=np.uint8), (360, 1))
    img[100:250, 200:300] = 30
    img[50:120, 450:600] = 250
    return np.dstack([img] * 3)


def test_black_and_uniform_frames_are_blind():
    assert frame_is_blind(np.zeros((360, 640, 3), np.uint8))
    assert frame_is_blind(np.full((360, 640, 3), 200, np.uint8))   # giay trang che ong kinh
    assert not frame_is_blind(_scene())


def test_cover_40s_reports_lost_once_then_restored():
    w = BlindWatch(lost_after=10, restore_after=3)
    dark, scene = np.zeros((360, 640, 3), np.uint8), _scene()
    events = []
    t = 0.0
    for _ in range(5):                       # binh thuong 5 giay
        events.append(w.update(scene, t)); t += 1
    for _ in range(40):                      # che 40 giay
        events.append((t, w.update(dark, t))); t += 1
    for _ in range(10):                      # mo lai
        events.append((t, w.update(scene, t))); t += 1
    got = [e for e in events if isinstance(e, tuple) and e[1]]
    assert [k for _, k in got] == ["LOST", "RESTORED"]
    assert got[0][0] - 5 <= 30               # bao trong 30 giay
    assert got[1][0] - 45 <= 60              # hoat dong lai trong 60 giay


def test_brief_cover_is_ignored():
    w = BlindWatch(lost_after=10, restore_after=3)
    dark, scene = np.zeros((36, 64, 3), np.uint8), _scene()
    out = [w.update(dark, t) for t in range(5)] + [w.update(scene, 5 + t) for t in range(5)]
    assert not any(out)
