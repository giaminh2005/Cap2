"""
backend/tele_charts.py  —  Bieu do (anh PNG) gui qua Telegram
==============================================================
Cung bang mau va phong chu voi bao cao PDF (report_export.py), nhung co anh
vua man hinh dien thoai (rong ~1100 px), chu to, it chi tiet.

    today_png(db)        luot vao theo gio hom nay: thuc te, cung thu tuan truoc, du bao
    week_png(db)         7 ngay gan nhat so voi 7 ngay truoc do
    demographics_png(db, days)   gioi tinh, nhom tuoi, nguon khach (uoc luong)
Moi ham tra ve bytes PNG, hoac None khi chua co du lieu.
"""

from datetime import timedelta

from .report_export import CHART, _plt
from .timeutil import local_now

DPI = 160


def _save(fig) -> bytes:
    import io

    import matplotlib.pyplot as plt
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _style(plt):
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["DejaVu Sans", "Arial"],
                         "font.size": 10, "axes.titlesize": 13})


def today_png(db):
    from .routers.insights import live
    lv = live(db)
    now = local_now()
    plt = _plt()
    _style(plt)
    hours = list(range(6, 24))
    fc = {f["hour"]: f for f in lv["forecast"]} if lv["forecast"] else {}
    if not fc:                                    # chua co du lieu tuan truoc -> chi ve hom nay
        from .routers.insights import _crossings_between
        day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
        cnt = [0] * 24
        for t in _crossings_between(db, day0, now + timedelta(seconds=1), "in"):
            cnt[t.hour] += 1
        fc = {h: {"hour": h, "actual": cnt[h] if h <= now.hour else None, "usual": None, "expected": None,
                  "last_week": None} for h in range(24)}
    actual = [fc[h]["actual"] or 0 for h in hours]
    if not any(actual) and not any((fc[h].get("expected") or 0) for h in hours):
        return None
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    bars = ax.bar(hours, [a if h <= now.hour else 0 for h, a in zip(hours, actual)], color=CHART["oxblood"],
                  width=0.7, label="Hôm nay")
    for b, h, a in zip(bars, hours, actual):
        if a and h <= now.hour:
            ax.annotate(str(a), (b.get_x() + b.get_width() / 2, a), ha="center", va="bottom", fontsize=8,
                        xytext=(0, 1), textcoords="offset points", color=CHART["ink"])
    lw = [fc[h].get("last_week") for h in hours]
    if any(v is not None for v in lw):
        ax.plot(hours, [v or 0 for v in lw], color=CHART["teal"], linewidth=1.8, label="Cùng thứ tuần trước")
    exp = [(h, fc[h]["expected"]) for h in hours if h >= now.hour and fc[h].get("expected") is not None]
    if exp:
        ax.plot([h for h, _ in exp], [v for _, v in exp], color=CHART["gold"], linewidth=2.2, marker="o",
                markersize=4, label="Dự báo")
    for w in lv.get("staffing") or []:
        ax.axvspan(w["from"] - 0.5, w["to"] - 0.5, color=CHART["warn"], alpha=0.12, linewidth=0)
    if 6 <= now.hour <= 23:
        ax.axvline(now.hour - 0.5 + now.minute / 60, color=CHART["stone"], linestyle="--", linewidth=1)
    ax.set_xticks(hours)
    ax.set_xticklabels([f"{h}h" for h in hours], fontsize=8)
    ax.grid(axis="x", visible=False)
    ax.set_title(f"Lượt vào cầu theo giờ · {now:%d/%m} (đến {now:%H:%M})", loc="left")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", ncol=3)
    ax.set_ylim(top=max([1] + actual + [v or 0 for v in lw] + [v for _, v in exp]) * 1.25)
    if lv.get("staffing"):
        ax.text(1.0, -0.16, "Vùng cam: khung giờ nên tăng người", transform=ax.transAxes, ha="right",
                fontsize=8, color=CHART["warn"])
    return _save(fig)


def week_png(db):
    from .routers.reports import report_summary
    today = local_now().strftime("%Y-%m-%d")
    cur = report_summary(period="week", date=today, db=db)
    prev_end = (local_now() - timedelta(days=7)).strftime("%Y-%m-%d")
    prev = report_summary(period="week", date=prev_end, db=db)
    y = [d["entries"] for d in cur["by_day"]]
    yp = [d["entries"] for d in prev["by_day"]]
    if not any(y) and not any(yp):
        return None
    from datetime import datetime
    short = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
    labels = [f"{short[datetime.strptime(d['date'], '%Y-%m-%d').weekday()]}\n{d['date'][8:]}/{d['date'][5:7]}"
              for d in cur["by_day"]]
    plt = _plt()
    _style(plt)
    fig, ax = plt.subplots(figsize=(7.0, 3.4))
    x = list(range(len(y)))
    bars = ax.bar(x, y, color=CHART["oxblood"], width=0.62, label="7 ngày qua")
    ax.plot(x, yp, color=CHART["stone"], linewidth=1.8, marker="o", markersize=4, label="7 ngày trước đó")
    for b, v in zip(bars, y):
        if v:
            ax.annotate(f"{v:,}".replace(",", "."), (b.get_x() + b.get_width() / 2, v), ha="center", va="bottom",
                        fontsize=8.5, xytext=(0, 1), textcoords="offset points")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.grid(axis="x", visible=False)
    tot, ptot = sum(y), sum(yp)
    ch = f" · {round((tot - ptot) / ptot * 100):+d}%" if ptot else ""
    ax.set_title(f"Lượt vào cầu 7 ngày: {tot:,}".replace(",", ".") + ch, loc="left")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.set_ylim(top=max([1] + y + yp) * 1.22)
    return _save(fig)


def demographics_png(db, days: int = 1):
    from .routers.reports import report_summary
    today = local_now()
    if days <= 1:
        r = report_summary(period="day", date=today.strftime("%Y-%m-%d"), db=db)
        title = f"Cơ cấu khách hôm nay · {today:%d/%m}"
    else:
        r = report_summary(period="custom", date_from=(today - timedelta(days=days - 1)).strftime("%Y-%m-%d"),
                           date_to=today.strftime("%Y-%m-%d"), db=db)
        title = f"Cơ cấu khách {days} ngày qua"
    dem = r["demographics"]
    if not dem.get("identified"):
        return None
    plt = _plt()
    _style(plt)
    fig, axes = plt.subplots(1, 3, figsize=(8.0, 3.2), gridspec_kw={"width_ratios": [1, 1, 1.5]})

    def donut(ax, labels, values, colors, sub):
        vals = [(lb, v, c) for lb, v, c in zip(labels, values, colors) if v]
        if not vals:
            ax.axis("off")
            return
        ax.pie([v for _, v, _ in vals], colors=[c for _, _, c in vals], startangle=90, counterclock=False,
               wedgeprops=dict(width=0.4, edgecolor="white"), autopct=lambda p: f"{p:.0f}%", pctdistance=0.79,
               textprops=dict(fontsize=9, color="white", fontweight="bold"))
        ax.legend([f"{lb} ({v})" for lb, v, _ in vals], loc="lower center", bbox_to_anchor=(0.5, -0.3),
                  ncol=1, frameon=False, fontsize=8.5)
        ax.set_title(sub, fontsize=11)

    donut(axes[0], ["Nam", "Nữ"], [dem["gender"].get("Man", 0), dem["gender"].get("Woman", 0)],
          [CHART["teal"], CHART["oxblood"]], "Giới tính")
    donut(axes[1], ["Trong nước/châu Á", "Quốc tế"],
          [dem["origin"].get("Trong nuoc", 0), dem["origin"].get("Nuoc ngoai", 0)],
          [CHART["gold"], CHART["stone"]], "Nguồn khách")
    ages = list(dem["age_range"].items())
    axes[2].barh([k for k, _ in ages][::-1], [v for _, v in ages][::-1], color=CHART["oxblood"], height=0.65)
    for i, (_, v) in enumerate(ages[::-1]):
        if v:
            axes[2].annotate(str(v), (v, i), xytext=(3, 0), textcoords="offset points", va="center", fontsize=8.5)
    axes[2].set_title("Nhóm tuổi", fontsize=11, loc="left")
    axes[2].grid(axis="y", visible=False)
    fig.suptitle(title + f" · {dem['identified']} khách nhận diện được", x=0.02, ha="left", fontsize=13,
                 fontweight="bold")
    fig.tight_layout(w_pad=1.2)
    return _save(fig)
