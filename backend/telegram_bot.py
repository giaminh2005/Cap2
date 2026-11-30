"""
backend/telegram_bot.py  —  Bot Telegram 2 chieu (luong nen)
=============================================================
Doc tin nhan gui TOI bot (getUpdates, long polling) va tra loi. Lenh (hien san trong o "Menu"
cua Telegram nho setMyCommands):

    /tinhhinh   tinh hinh cau ngay luc nay (nut 🔄 Cap nhat sua TAI CHO, khong gui them tin)
    /homnay     tong ket hom nay: luot khach, so voi tuan truoc, an toan, co cau khach, du bao
    /bieudo     ANH bieu do luot vao theo gio: hom nay, cung thu tuan truoc, du bao, khung gio dong
    /dubao      du bao phan con lai trong ngay + lich tang nguoi soat ve
    /cocau      ANH co cau khach (gioi tinh, nhom tuoi, nguon khach) hom nay / 7 ngay
    /tuan       ANH 7 ngay qua so voi 7 ngay truoc
    /suco       su co dang mo           /camera   trang thai 2 camera
    /baocao     gui PDF bao cao: /baocao (hom nay) · /baocao 25/11 · /baocao 20/11 26/11 (khoang ngay)
    /menu       bang nut bam            /start /help  huong dan + chat_id

Nut bam duoi tin canh bao: ✅ Đã xử lý (ack:<id>) · 📍 Tình hình · 📈 Biểu đồ · ☰ Menu.
Chi chat da co trong danh sach "Nguoi nhan canh bao" moi duoc xem so lieu / bam nut.
Chat la -> bot tra loi chat_id de quan tri vien them vao.

Vi getUpdates chi cho 1 noi doc, khi bot chay thi trang "Nguoi nhan canh bao"
lay danh sach chat vua nhan tin tu SEEN (xem routers/admin.py).
Tat bang SMARTCAU_DISABLE_SCHEDULER=1 (khi chay test).
"""

import os
import re
import threading
import time
from datetime import datetime, timedelta
from html import escape

from . import messages, notify
from .database import SessionLocal

SEEN = {}            # chat_id -> {chat_id, name, type, username}
_state = {"running": False, "offset": 0, "commands_for": None}

COMMANDS = [
    ("tinhhinh", "Tình hình trên cầu ngay lúc này"),
    ("homnay", "Tổng kết hôm nay"),
    ("bieudo", "Biểu đồ lượt khách hôm nay"),
    ("dubao", "Dự báo và lịch tăng người"),
    ("cocau", "Cơ cấu khách: giới tính, tuổi, nguồn khách"),
    ("tuan", "7 ngày qua so với tuần trước"),
    ("suco", "Sự cố đang mở"),
    ("camera", "Trạng thái camera"),
    ("baocao", "PDF báo cáo: /baocao · /baocao 25/11 · /baocao 20/11 26/11"),
    ("menu", "Bảng nút bấm"),
    ("help", "Hướng dẫn"),
]

HELP = ("🤖 <b>SmartCau AI · Bot Chùa Cầu</b>\n\n"
        "<b>Xem nhanh</b>\n"
        "/tinhhinh — tình hình trên cầu ngay lúc này\n"
        "/homnay — tổng kết hôm nay\n"
        "/dubao — dự báo và lịch tăng người\n\n"
        "<b>Biểu đồ</b>\n"
        "/bieudo — lượt khách theo giờ hôm nay\n"
        "/cocau — cơ cấu khách\n"
        "/tuan — 7 ngày qua\n\n"
        "<b>Khác</b>\n"
        "/suco — sự cố đang mở · /camera — camera\n"
        "/baocao — PDF hôm nay · <code>/baocao 25/11</code> · <code>/baocao 20/11 26/11</code>\n\n"
        "Khi có cảnh báo Đỏ, bấm <b>✅ Đã xử lý</b> ngay dưới tin nhắn để nhận xử lý.\n"
        "Gõ /menu bất cứ lúc nào để hiện bảng nút.")

ALIASES = {
    "/tinhhinh": "status", "/status": "status", "/tinh_hinh": "status",
    "/homnay": "today", "/today": "today",
    "/bieudo": "chart", "/chart": "chart",
    "/dubao": "forecast", "/forecast": "forecast",
    "/cocau": "demo", "/demographics": "demo",
    "/tuan": "week", "/week": "week",
    "/suco": "incidents", "/incidents": "incidents",
    "/camera": "cameras", "/cameras": "cameras",
    "/baocao": "report", "/report": "report",
    "/menu": "menu",
    "/start": "help", "/help": "help", "/trogiup": "help",
}


def menu_buttons():
    rows = [[("📍 Tình hình", "status"), ("📊 Hôm nay", "today")],
            [("📈 Biểu đồ", "chart"), ("🔮 Dự báo", "forecast")],
            [("👥 Cơ cấu khách", "demo"), ("📅 7 ngày", "week")],
            [("🚨 Sự cố", "incidents"), ("📷 Camera", "cameras")],
            [("📄 PDF hôm nay", "pdf")]]
    if notify.WEB_URL:
        rows.append([("🖥 Mở trang quản lý", notify.WEB_URL)])
    return rows


def status_buttons():
    return [[("🔄 Cập nhật", "refresh"), ("📈 Biểu đồ", "chart")], [("☰ Menu", "menu")]]


def running() -> bool:
    return _state["running"]


def _chat_name(chat: dict) -> str:
    return (chat.get("title") or " ".join(x for x in (chat.get("first_name"), chat.get("last_name")) if x)
            or chat.get("username") or str(chat["id"]))


def _remember(chat: dict):
    cid = str(chat["id"])
    SEEN[cid] = {"chat_id": cid, "name": _chat_name(chat), "type": chat.get("type"), "username": chat.get("username")}


def _allowed(db, chat_id: str) -> bool:
    from .routers.admin import Recipient
    return db.query(Recipient).filter(Recipient.address == chat_id, Recipient.channel == "telegram").first() is not None


def _open_incidents_text(db) -> str:
    from .routers.alerts import Incident
    rows = db.query(Incident).filter(Incident.closed_at.is_(None)).order_by(Incident.id).all()
    if not rows:
        return "✅ Không có sự cố nào đang mở."
    out = ["🚨 <b>SỰ CỐ ĐANG MỞ</b>", ""]
    for i in rows:
        mins = int((datetime.utcnow() - i.opened_at).total_seconds() // 60)
        out.append(f"• <b>#{i.id}</b> · {mins} phút · cao nhất {i.peak_count} người\n   "
                   + (f"đã nhận bởi {escape(i.acked_by)}" if i.acked_at else "<b>chưa ai nhận</b>"))
    return "\n".join(out)


_DATE = re.compile(r"^(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?$|^(\d{4})-(\d{2})-(\d{2})$")


def parse_date_arg(s: str, today: datetime):
    """'25/11' '25/11/2026' '2026-11-25' 'homnay' 'homqua' -> datetime (00:00). Sai -> ValueError."""
    s = s.strip().lower()
    base = today.replace(hour=0, minute=0, second=0, microsecond=0)
    if s in ("homnay", "hôm_nay", "today"):
        return base
    if s in ("homqua", "hôm_qua", "yesterday"):
        return base - timedelta(days=1)
    m = _DATE.match(s)
    if not m:
        raise ValueError(s)
    if m.group(4):
        return datetime(int(m.group(4)), int(m.group(5)), int(m.group(6)))
    y = int(m.group(3)) if m.group(3) else base.year
    y = y + 2000 if y < 100 else y
    d = datetime(y, int(m.group(2)), int(m.group(1)))
    if not m.group(3) and d > base:          # "25/12" vao thang 1 -> nam ngoai
        d = d.replace(year=y - 1)
    return d


def report_pdf(db, args):
    """(ten_tep, bytes, chu_thich) cho /baocao [ngay] [den_ngay]."""
    from .report_export import period_label, to_pdf
    from .routers.reports import report_summary
    from .timeutil import local_now
    today = local_now()
    days = [parse_date_arg(a, today) for a in args[:2]] or [today.replace(hour=0, minute=0, second=0, microsecond=0)]
    if len(days) == 1:
        r = report_summary(period="day", date=days[0].strftime("%Y-%m-%d"), db=db)
    else:
        d1, d2 = sorted(days)
        r = report_summary(period="custom", date_from=d1.strftime("%Y-%m-%d"), date_to=d2.strftime("%Y-%m-%d"), db=db)
    name = f"bao_cao_{r['date_from']}" + ("" if r["date_from"] == r["date_to"] else f"_{r['date_to']}") + ".pdf"
    cap = (f"📎 <b>Báo cáo {period_label(r)}</b>\n🎫 {messages.num(r['total_entries'])} lượt vào cầu · "
           f"🚨 {r['incidents']} sự cố")
    return name, to_pdf(r), cap


class _Out:
    """Cac cach tra loi. Mac dinh goi Telegram that; test truyen ham gia vao."""

    def __init__(self, send=None, answer=None, photo=None, doc=None, edit=None):
        self.send = send or (lambda cid, text, btn=None: notify._send_telegram(cid, text, btn))
        self.answer = answer or (lambda qid, text: notify.telegram_api("answerCallbackQuery", callback_query_id=qid, text=text))
        self.photo = photo or (lambda cid, png, caption, btn=None: notify.send_photo(cid, png, caption, btn))
        self.doc = doc or (lambda cid, name, content, caption: notify.send_file(cid, name, content, caption))
        self.edit = edit or (lambda cid, mid, text, btn=None: notify.edit_message(cid, mid, text, btn))


def _do(action: str, db, cid: str, out: _Out, args=(), message_id=None) -> str:
    """Thuc hien 1 hanh dong (tu lenh go tay hoac nut bam). Tra ve ten hanh dong."""
    from . import tele_charts
    from .routers.alerts import buttons

    if action == "status":
        out.send(cid, messages.status_message(db), status_buttons())
    elif action == "refresh":
        if message_id is None or out.edit(cid, message_id, messages.status_message(db), status_buttons()) != "ok":
            out.send(cid, messages.status_message(db), status_buttons())
    elif action == "today":
        out.send(cid, messages.today_message(db), [[("📈 Biểu đồ", "chart"), ("👥 Cơ cấu khách", "demo")],
                                                   [("🔮 Dự báo", "forecast"), ("☰ Menu", "menu")]])
    elif action == "forecast":
        out.send(cid, messages.forecast_message(db), [[("📈 Biểu đồ", "chart"), ("☰ Menu", "menu")]])
    elif action == "chart":
        png = tele_charts.today_png(db)
        if png is None:
            out.send(cid, "📈 Hôm nay chưa có lượt khách nào để vẽ biểu đồ.", [[("☰ Menu", "menu")]])
        else:
            from .routers.insights import live
            lv = live(db)
            cap = "📈 <b>Lượt vào cầu theo giờ hôm nay</b>"
            if lv.get("vs_last_week_pct") is not None:
                cap += f"\n↔️ So với cùng giờ tuần trước: <b>{messages.pct_txt(lv['vs_last_week_pct'])}</b>"
            if lv["expected_peak"]:
                cap += f"\n🔮 Cao điểm dự kiến: <b>{lv['expected_peak']['hour']}h</b>"
            out.photo(cid, png, cap, [[("📅 7 ngày", "week"), ("👥 Cơ cấu khách", "demo")], [("☰ Menu", "menu")]])
    elif action == "week":
        png = tele_charts.week_png(db)
        if png is None:
            out.send(cid, "📅 Chưa có dữ liệu 7 ngày qua.", [[("☰ Menu", "menu")]])
        else:
            out.photo(cid, png, "📅 <b>7 ngày qua so với 7 ngày trước đó</b>",
                      [[("📈 Hôm nay", "chart"), ("👥 Cơ cấu 7 ngày", "demo7")], [("☰ Menu", "menu")]])
    elif action in ("demo", "demo7"):
        days = 7 if action == "demo7" else 1
        png = tele_charts.demographics_png(db, days)
        btn = [[("👥 7 ngày qua", "demo7") if days == 1 else ("👥 Hôm nay", "demo"), ("☰ Menu", "menu")]]
        if png is None:
            out.send(cid, messages.demographics_message(db, days), btn)
        else:
            out.photo(cid, png, messages.demographics_message(db, days), btn)
    elif action == "incidents":
        out.send(cid, _open_incidents_text(db), buttons())
    elif action == "cameras":
        out.send(cid, messages.cameras_message(db), [[("📍 Tình hình", "status"), ("☰ Menu", "menu")]])
    elif action in ("report", "pdf"):
        try:
            name, pdf, cap = report_pdf(db, list(args))
        except ValueError:
            out.send(cid, "❓ Ngày không hợp lệ. Ví dụ: <code>/baocao 25/11</code> hoặc "
                          "<code>/baocao 20/11 26/11</code>", None)
            return "report-bad-date"
        out.doc(cid, name, pdf, cap)
        action = "report"
    elif action == "menu":
        out.send(cid, "☰ <b>Chọn thông tin cần xem</b>", menu_buttons())
    elif action == "help":
        out.send(cid, HELP, menu_buttons())
    else:
        return None
    return action


def handle_update(upd: dict, send=None, answer=None, photo=None, doc=None, edit=None):
    """Xu ly 1 update cua Telegram. Tra ve ten hanh dong (de kiem thu)."""
    from .routers.alerts import Incident, acknowledge

    out = _Out(send, answer, photo, doc, edit)
    msg = upd.get("message") or upd.get("channel_post")
    cq = upd.get("callback_query")
    chat = (msg or {}).get("chat") or ((cq or {}).get("message") or {}).get("chat")
    if not chat:
        if upd.get("my_chat_member", {}).get("chat"):
            _remember(upd["my_chat_member"]["chat"])
        return None
    _remember(chat)
    cid = str(chat["id"])
    with SessionLocal() as db:
        allowed = _allowed(db, cid)
        if cq is not None:
            data = cq.get("data") or ""
            if not allowed:
                out.answer(cq["id"], "Bạn chưa có trong danh sách người nhận cảnh báo.")
                return "denied"
            who = _chat_name(cq.get("from") or chat)
            if data.startswith("ack:"):
                inc = db.query(Incident).filter(Incident.id == int(data[4:] or 0)).first()
                if inc is None or inc.closed_at is not None:
                    out.answer(cq["id"], "Sự cố này đã đóng.")
                    return "ack-closed"
                if inc.acked_at is not None:
                    out.answer(cq["id"], f"{inc.acked_by} đã nhận xử lý trước đó.")
                    return "ack-dup"
                acknowledge(db, inc, who, via="telegram")
                out.answer(cq["id"], f"Đã ghi nhận: {who} xử lý sự cố #{inc.id}.")
                return "ack"
            slow = data in ("chart", "week", "demo", "demo7", "pdf")
            out.answer(cq["id"], "Đang chuẩn bị…" if slow else ("Đã cập nhật" if data == "refresh" else ""))
            mid = ((cq.get("message") or {}).get("message_id"))
            return _do(data or "status", db, cid, out, message_id=mid) or "status"
        text = (msg.get("text") or "").strip()
        parts = text.split()
        cmd = parts[0].split("@")[0].lower() if text.startswith("/") else ""
        if not allowed:
            if cmd or chat.get("type") == "private":
                out.send(cid, f"👋 Xin chào! Bot này dành cho đội vận hành Chùa Cầu.\n"
                              f"Chat ID của bạn: <code>{cid}</code>\n"
                              "Gửi số này cho quản trị viên để được thêm vào danh sách nhận cảnh báo.", None)
            return "unknown-chat"
        action = ALIASES.get(cmd)
        if action is None:
            if chat.get("type") == "private" and text:
                out.send(cid, "Mình chưa hiểu lệnh này. Chọn bên dưới nhé 👇", menu_buttons())
                return "menu"
            return None
        return _do(action, db, cid, out, args=parts[1:])


def set_commands():
    """Dang ky danh sach lenh de Telegram hien o nut "Menu" canh o nhap tin."""
    ok, _ = notify.telegram_api("setMyCommands", commands=[{"command": c, "description": d} for c, d in COMMANDS])
    return ok


def _loop():
    while True:
        if not notify.telegram_token():
            _state["running"] = False
            time.sleep(10)
            continue
        _state["running"] = True
        if _state["commands_for"] != notify.telegram_token():
            if set_commands():
                _state["commands_for"] = notify.telegram_token()
        ok, res = notify.telegram_api("getUpdates", offset=_state["offset"], timeout=25,
                                      allowed_updates=["message", "callback_query", "my_chat_member", "channel_post"])
        if not ok:
            time.sleep(5)
            continue
        for upd in res:
            _state["offset"] = upd["update_id"] + 1
            try:
                handle_update(upd)
            except Exception as e:   # 1 tin loi khong lam bot dung
                print(f"[telegram_bot] Lỗi xử lý tin: {e}")


def start():
    if os.environ.get("SMARTCAU_DISABLE_SCHEDULER") or os.environ.get("SMARTCAU_DISABLE_BOT"):
        return None
    t = threading.Thread(target=_loop, daemon=True, name="telegram-bot")
    t.start()
    return t
