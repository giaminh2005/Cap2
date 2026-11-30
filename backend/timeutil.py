"""
backend/timeutil.py  (MODULE M2 - Nen tang) — gio dia phuong dung chung
=======================================================================
CSDL luu thoi gian theo UTC (datetime.utcnow). Moi phep "chot ngay", thong
ke theo gio/ngay va gio mo cua deu tinh theo gio Viet Nam (UTC+7, doi duoc
qua bien moi truong SMARTCAU_UTC_OFFSET_HOURS).
"""

import os
from datetime import datetime, timedelta

UTC_OFFSET_HOURS = float(os.environ.get("SMARTCAU_UTC_OFFSET_HOURS", "7"))
LOCAL_UTC_OFFSET = timedelta(hours=UTC_OFFSET_HOURS)


def utcnow() -> datetime:
    return datetime.utcnow()


def local_now() -> datetime:
    return datetime.utcnow() + LOCAL_UTC_OFFSET


def to_local(dt_utc: datetime) -> datetime:
    return dt_utc + LOCAL_UTC_OFFSET


def local_day_range_utc(day_from: datetime, day_to: datetime):
    """[00:00 ngay day_from, 00:00 ngay sau day_to) theo gio dia phuong -> UTC."""
    start = datetime(day_from.year, day_from.month, day_from.day) - LOCAL_UTC_OFFSET
    end = datetime(day_to.year, day_to.month, day_to.day) + timedelta(days=1) - LOCAL_UTC_OFFSET
    return start, end


def parse_day(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d")


MAX_REPLAY_AGE = timedelta(hours=48)


def client_time_utc(value):
    """Thoi diem camera ghi su kien (UTC, ISO) khi gui BU sau luc mat ket noi may chu.
    Tra ve datetime UTC (naive) hop le, hoac None (khong co / sai dinh dang / qua cu > 48 gio /
    o tuong lai > 2 phut do lech dong ho) -> dung gio may chu nhu cu."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = (dt - dt.utcoffset()).replace(tzinfo=None)
    now = datetime.utcnow()
    if dt > now + timedelta(minutes=2) or now - dt > MAX_REPLAY_AGE:
        return None
    return min(dt, now)


def iso(dt):
    return dt.isoformat() if dt else None
