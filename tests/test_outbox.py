"""
tests/test_outbox.py  —  Hop thu cho cua camera (gui bu khi mat ket noi may chu)
CHAY: pytest tests/test_outbox.py -q
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ai_engine"))

from outbox import OFFLINE, Outbox  # noqa: E402


def test_only_statistics_are_kept():
    assert Outbox.keeps("/bridge/crossing") and Outbox.keeps("/visit_events") and Outbox.keeps("/facade_pass")
    assert not Outbox.keeps("/system_events") and not Outbox.keeps("/occupancy") and not Outbox.keeps("/bridge/heartbeat")


def test_flush_in_order_with_client_time_and_stops_when_offline(tmp_path):
    ob = Outbox(1, folder=str(tmp_path))
    for i in range(3):
        ob.add("/bridge/crossing", {"camera_id": 1, "direction": "in", "track_id": i}, when=f"2026-11-30T04:0{i}:00Z")
    sent, online = [], [True, False]

    def send(path, payload):
        if not online[0]:
            return OFFLINE
        sent.append(payload)
        if len(sent) == 2:
            online[0] = False          # rot mang giua chung
        return {"ok": True}

    assert ob.flush(send) == 2 and len(ob) == 1
    assert [p["track_id"] for p in sent] == [0, 1] and sent[0]["client_time"] == "2026-11-30T04:00:00Z"
    online[0] = True
    assert ob.flush(send) == 1 and len(ob) == 0 and sent[-1]["track_id"] == 2


def test_survives_restart_and_skips_rejected(tmp_path):
    ob = Outbox(2, folder=str(tmp_path))
    ob.add("/visit_events", {"track_id": 7})
    ob.add("/visit_events", {"track_id": 8})
    again = Outbox(2, folder=str(tmp_path))            # tat camera roi bat lai
    assert len(again) == 2
    assert again.flush(lambda p, d: None) == 2          # may chu tu choi (4xx) -> bo, khong ket
    assert len(Outbox(2, folder=str(tmp_path))) == 0
