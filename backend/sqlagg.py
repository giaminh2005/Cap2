"""
backend/sqlagg.py  —  Dem theo ngay / gio / 15 phut NGAY TRONG CSDL (GROUP BY)
==============================================================================
Truoc day cac bao cao tai TUNG DONG (moi luot qua vach, moi ho so khach) ve may chu roi moi dem.
Voi CSDL online (Supabase) mot thang ~100.000 dong phai truyen qua mang moi lan mo trang -> cham.
Nay CSDL tu dem va chi tra ve vai tram dong tong hop.

    group_counts(db, ts_col, filters, parts=("day", "hour"), offset=timedelta(hours=7), extra=(col, ...))
        -> [(day "YYYY-MM-DD", hour int, ..., extra..., so dong), ...]

parts chon trong: "day" (YYYY-MM-DD), "hour" (0-23), "q15" (0-3: phut 0-14, 15-29, 30-44, 45-59).
offset: cong vao cot thoi gian truoc khi tach ngay / gio (cot UTC -> gio Viet Nam). Cot da la gio dia
phuong (local_time) thi de timedelta(0).
Ho tro SQLite va PostgreSQL; CSDL khac tu dong dem bang Python (ket qua y het, chi cham hon).
"""

from datetime import timedelta

from sqlalchemy import Integer, cast, extract, func, literal_column


def _exprs(dialect: str, col, offset: timedelta):
    secs = int(offset.total_seconds())
    if dialect == "sqlite":
        mod = f"{secs:+d} seconds"
        return {"day": func.strftime("%Y-%m-%d", col, mod),
                "hour": cast(func.strftime("%H", col, mod), Integer),
                "q15": cast(func.strftime("%M", col, mod), Integer) // 15}
    if dialect == "postgresql":
        shifted = col + literal_column(f"interval '{secs} seconds'") if secs else col
        return {"day": func.to_char(shifted, "YYYY-MM-DD"),
                "hour": cast(extract("hour", shifted), Integer),
                "q15": cast(func.floor(extract("minute", shifted) / 15), Integer)}
    return None


def _python_parts(ts, parts, offset):
    t = ts + offset
    out = []
    for p in parts:
        out.append(t.strftime("%Y-%m-%d") if p == "day" else t.hour if p == "hour" else t.minute // 15)
    return tuple(out)


def group_counts(db, ts_col, filters, parts=("day", "hour"), offset: timedelta = timedelta(0), extra=()):
    dialect = db.get_bind().dialect.name
    ex = _exprs(dialect, ts_col, offset)
    if ex is not None:
        keys = [ex[p].label(p) for p in parts] + list(extra)
        q = db.query(*keys, func.count().label("n")).filter(*filters).group_by(*keys)
        return [tuple(r) for r in q.all()]
    counts = {}
    for row in db.query(ts_col, *extra).filter(*filters).all():
        if row[0] is None:
            continue
        k = _python_parts(row[0], parts, offset) + tuple(row[1:])
        counts[k] = counts.get(k, 0) + 1
    return [k + (n,) for k, n in counts.items()]


def hourly(db, ts_col, filters, offset: timedelta = timedelta(0)):
    """[24] so dong theo gio (gio sau khi cong offset)."""
    out = [0] * 24
    for h, n in group_counts(db, ts_col, filters, parts=("hour",), offset=offset):
        if h is not None:
            out[int(h)] += n
    return out
