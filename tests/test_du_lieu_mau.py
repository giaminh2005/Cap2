"""
tests/test_du_lieu_mau.py  —  Cong cu nap du lieu mau va dem theo nhom trong CSDL (sqlagg)
"""

import os
import random
import sys
from datetime import datetime, timedelta

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

import tao_du_lieu_mau as tdm  # noqa: E402
from backend import sqlagg  # noqa: E402
from backend.database import ensure_schema  # noqa: E402
from backend.models import User  # noqa: E402
from backend.routers.bridge import BridgeCrossing  # noqa: E402
from backend.timeutil import LOCAL_UTC_OFFSET, local_now  # noqa: E402


def _session(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'mau.db'}")
    tdm._models()                                  # nap moi bang vao metadata
    ensure_schema(eng)
    return sessionmaker(bind=eng)


def test_group_counts_sql_matches_python(tmp_path, monkeypatch):
    S = _session(tmp_path)
    db = S()
    rng = random.Random(1)
    base = datetime(2026, 11, 1)
    for i in range(500):
        t = base + timedelta(seconds=rng.randint(0, 3 * 86400))
        db.add(BridgeCrossing(timestamp=t, local_time=t + LOCAL_UTC_OFFSET, camera_id=rng.choice((1, 2)),
                              direction=rng.choice(("in", "out")), track_id=i, onbridge_after=0))
    db.commit()
    flt = [BridgeCrossing.direction == "in"]
    args = (db, BridgeCrossing.timestamp, flt)
    kw = dict(parts=("day", "hour", "q15"), offset=LOCAL_UTC_OFFSET, extra=(BridgeCrossing.camera_id,))
    in_sql = sorted((d, int(h), int(q), c, n) for d, h, q, c, n in sqlagg.group_counts(*args, **kw))
    monkeypatch.setattr(sqlagg, "_exprs", lambda *a: None)          # CSDL khac -> dem bang Python
    in_py = sorted(sqlagg.group_counts(*args, **kw))
    assert in_sql == in_py and sum(r[-1] for r in in_sql) == db.query(BridgeCrossing).filter(*flt).count()
    db.close()


def test_seed_skips_real_days_and_remove_keeps_real_rows(tmp_path):
    S = _session(tmp_path)
    db = S()
    real_day = (local_now() - timedelta(days=2)).replace(hour=9, minute=0, second=0, microsecond=0)
    db.add(BridgeCrossing(timestamp=real_day - LOCAL_UTC_OFFSET, local_time=real_day, camera_id=1, direction="in",
                          track_id=7, onbridge_after=1))
    db.add(User(username="that", password_hash="x", role="admin"))
    db.commit()
    db.close()

    totals, days = tdm.seed(4, write=True, seed_value=3, base=300, Session=S)
    assert days == 3 and totals["crossings"] > 0 and totals["visits"] > 0
    db = S()
    days_seeded = {t.date() for (t,) in db.query(BridgeCrossing.local_time)
                   .filter(BridgeCrossing.track_id >= tdm.SAMPLE_TRACK_BASE).all()}
    assert real_day.date() not in days_seeded and len(days_seeded) == 3
    db.close()

    _, again = tdm.seed(4, write=True, seed_value=3, base=300, Session=S)   # chay lai: khong nap trung
    assert again == 0

    assert tdm.remove(yes=True, Session=S) > 0
    db = S()
    assert db.query(BridgeCrossing).count() == 1                           # chi con luot that
    assert db.query(User).filter(User.username == "that").count() == 1    # tai khoan khong bi dong toi
    db.close()


def test_today_plan_stops_at_now_without_open_incidents():
    day = datetime(2026, 11, 28)            # thu Bay: dong khach, chac chan co su co
    now = day.replace(hour=14, minute=30)
    plan = tdm.plan_day(day, random.Random(5), 2400, 20, (7, 0), (21, 30), LOCAL_UTC_OFFSET, until=now)
    cut = now - LOCAL_UTC_OFFSET
    assert plan["crossings"] and max(c["timestamp"] for c in plan["crossings"]) <= cut
    assert all(i["closed_at"] is not None and i["closed_at"] <= cut for i in plan["incidents"])
    assert plan["tickets"] == []
