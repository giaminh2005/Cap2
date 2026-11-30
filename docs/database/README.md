# Cơ sở dữ liệu SmartCau AI

## Cách tạo và nâng cấp CSDL

- Mặc định dùng SQLite, tệp `backend/smartcau.db` (không đưa lên GitHub, đã có trong `.gitignore`). Đổi sang PostgreSQL/MySQL bằng biến `SMARTCAU_DATABASE_URL`.
- Khi khởi động, `backend/main.py` gọi `backend/database.py::ensure_schema()`:
  1. tạo các bảng còn thiếu (`Base.metadata.create_all`);
  2. so cột trong code với cột trong CSDL, cột mới được thêm bằng `ALTER TABLE ... ADD COLUMN`.
  Vì vậy tệp `.db` cũ vẫn chạy khi code thêm cột. `ensure_schema` **không** đổi kiểu, không xóa cột, không thêm ràng buộc.
- Thay đổi khác (thêm khóa ngoại, đổi kiểu, tách bảng) phải viết thành tệp migration đánh số trong thư mục này và chạy tay sau khi sao lưu CSDL.

## Các tệp

| Tệp | Nội dung | Trạng thái |
|---|---|---|
| `000_initial_schema.sql` | Lược đồ hiện hành, 16 bảng, khớp các lớp SQLAlchemy | Đang dùng |
| `001_proposed_constraints.sql` | Thêm khóa ngoại, UNIQUE (date, hour) cho vé, CHECK, bảng `recipient_topics` | Đề xuất, chưa áp dụng vào code |
| `../../sample_data/sample_day.sql` | Dữ liệu mẫu một ngày vận hành (10/11/2026) | Dùng để thử, demo |
| `../../tools/tao_du_lieu_mau.py` | Sinh dữ liệu mẫu N ngày gần nhất (mặc định 30) vào CSDL đang dùng | Thử Dự báo, Báo cáo, Telegram |

## Nạp dữ liệu mẫu vào một CSDL riêng

```bash
python - <<'PY'
import sqlite3
c = sqlite3.connect("backend/sample.db")
c.executescript(open("docs/database/000_initial_schema.sql", encoding="utf-8").read())
c.executescript(open("sample_data/sample_day.sql", encoding="utf-8").read())
PY
# chạy backend trên CSDL mẫu (Windows PowerShell: $env:SMARTCAU_DATABASE_URL="sqlite:///backend/sample.db")
SMARTCAU_DATABASE_URL=sqlite:///backend/sample.db uvicorn backend.main:app --port 8000
```

Tài khoản mẫu: `admin`, `quanly`, `truc1`, mật khẩu `SmartCau@2026`.

## Nạp dữ liệu mẫu ~1 tháng vào CSDL đang dùng (SQLite hoặc Supabase)

Dùng khi cần thử Dự báo, Báo cáo tuần / tháng, Telegram `/dubao` mà chưa có đủ dữ liệu camera. Công cụ đọc `SMARTCAU_DATABASE_URL` trong `.env` giống backend.

```powershell
python tools/tao_du_lieu_mau.py                  # xem trước, chưa ghi gì
python tools/tao_du_lieu_mau.py --ghi --hom-nay  # nạp 30 ngày + hôm nay đến giờ hiện tại
python tools/tao_du_lieu_mau.py --xoa            # gỡ toàn bộ dữ liệu mẫu (gõ XOA để xác nhận)
```

- Ghi vào: `bridge_crossings`, `visit_events`, `occupancy_snapshots`, `facade_passes`, `system_events`, `incidents`, `ticket_counts`.
- Không đụng: `users`, `auth_tokens`, `audit_log`, `recipients`, `system_config`, `bridge_state`, `occupancy_state`, `camera_status`, `daily_reports`.
- Ngày đã có dữ liệu thật (camera đã gửi) được bỏ qua; chạy lại không nạp trùng.
- Dấu nhận biết để gỡ: `track_id >= 900000000`, ghi chú `Dữ liệu mẫu`, `entered_by = du_lieu_mau`. Số người theo phút và lượt mặt tiền không có cột đánh dấu, được gỡ theo các ngày mẫu.

## Quy ước

- Thời gian lưu UTC; `bridge_crossings.local_time` lưu giờ Việt Nam; thống kê dùng `backend/timeutil.py`.
- Mã lưu CSDL không đổi: `Man`/`Woman`, `Trong nuoc`/`Nuoc ngoai`, `OK`/`WARNING`/`ALERT`/`CRITICAL`, `in`/`out`.
- Thêm bảng/cột: khai báo trong lớp SQLAlchemy, `ensure_schema` tự thêm cột; cập nhật `000_initial_schema.sql` cho khớp.
