# SmartCau AI

Hệ thống hỗ trợ điều tiết khách tại **Chùa Cầu, Hội An** (Nhóm 50 · 49K22.3). Hai camera ở hai đầu cầu đếm lượt vào/ra bằng AI, máy chủ tính số người đang trên cầu, cảnh báo quá tải qua web, Telegram và hai bảng LED.

Hệ thống gồm 3 phần, chạy trong 3 cửa sổ PowerShell riêng:

| Phần | Thư mục | Vai trò |
| --- | --- | --- |
| Backend (máy chủ) | `backend/` | API FastAPI, cơ sở dữ liệu, bot Telegram, báo cáo tự động, bảng LED |
| Web quản lý | `frontend/` | Giao diện Streamlit cho Quản trị viên, Quản lý, Người trực |
| Camera AI | `ai_engine/` | Đếm người qua vạch (YOLOv8), ước lượng giới tính, tuổi, nguồn khách (InsightFace) |

---

## 1. Cài đặt (làm một lần)

Cần **Python 3.11 hoặc 3.12** và Git. Mọi lệnh trong tài liệu này chạy từ **thư mục gốc dự án** (thư mục chứa `README.md`), không chạy từ trong `backend/` hay `tools/`.

**Windows (PowerShell)**

```powershell
git clone https://github.com/giaminh2005/Cap2.git
cd Cap2
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python tools/sua_opencv.py
```

Nếu PowerShell báo không cho chạy script khi kích hoạt `.venv`, chạy một lần `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` rồi kích hoạt lại.

**macOS / Linux**

```bash
git clone https://github.com/giaminh2005/Cap2.git
cd Cap2
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python tools/sua_opencv.py
```

`tools/sua_opencv.py` kiểm tra OpenCV mở được cửa sổ camera. DeepFace hay cài kèm bản OpenCV không có giao diện, lệnh này tự gỡ và cài lại bản đúng. **Chạy lại sau mỗi lần `pip install`.**

Mô hình AI tự tải ở lần chạy camera đầu tiên (cần Internet): `yolov8n.pt` và `yolov8n-pose.pt` đã có sẵn trong repo, InsightFace `buffalo_s` (~120 MB) tải vào `ai_engine/models/buffalo_s/`, mô hình nguồn khách của DeepFace (~537 MB) tải vào thư mục người dùng.

Mỗi lần mở cửa sổ PowerShell mới, `cd` vào thư mục dự án và chạy `.venv\Scripts\Activate.ps1` trước khi chạy lệnh.

## 2. Cấu hình cơ sở dữ liệu

| Chế độ | Cách đặt |
| --- | --- |
| SQLite trên máy (mặc định) | Không cần làm gì. Backend tự tạo `backend/smartcau.db`. |
| PostgreSQL dùng chung (Supabase) | Tạo tệp `.env` ở thư mục gốc với dòng `SMARTCAU_DATABASE_URL=...` |

```dotenv
SMARTCAU_DATABASE_URL=postgresql://USER:PASSWORD@HOST:PORT/DATABASE
```

Lấy chuỗi kết nối trong Supabase: **Project Settings → Database → Connection string**. Backend tự tạo bảng và thêm cột còn thiếu khi khởi động. Tệp `.env` không được đưa lên Git, mỗi máy tự tạo.

Biến môi trường đặt trong terminal được ưu tiên hơn `.env`. Các biến hay dùng:

| Biến | Tác dụng |
| --- | --- |
| `SMARTCAU_DATABASE_URL` | Chọn cơ sở dữ liệu (xem trên) |
| `SMARTCAU_DISABLE_SCHEDULER=1` | Tắt lịch báo cáo và bot Telegram (dùng khi demo, thử nghiệm) |
| `SMARTCAU_API_KEY` | Bắt camera và công cụ gửi dữ liệu phải có khóa (`--api-key` hoặc cùng biến này ở máy camera) |
| `SMARTCAU_API` | Địa chỉ backend cho web, camera và công cụ (mặc định `http://127.0.0.1:8000`) |
| `SMARTCAU_DEMOGRAPHICS_BACKEND=deepface` | Ở máy camera: dùng DeepFace thay InsightFace để đoán tuổi, giới tính |

## 3. Chạy hệ thống trên một máy

Mở **3 cửa sổ PowerShell**, kích hoạt `.venv` ở mỗi cửa sổ, chạy theo thứ tự:

```powershell
# Cửa sổ 1 - backend (chạy trước, để mở suốt)
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

# Cửa sổ 2 - web quản lý
python -m streamlit run frontend/app.py

# Cửa sổ 3 - camera đầu cầu 1 bằng webcam laptop
python ai_engine/camera_bridge.py --camera-id 1 --source 0
```

| Địa chỉ | Nội dung |
| --- | --- |
| http://localhost:8501 | Web quản lý (đăng nhập ở đây) |
| http://127.0.0.1:8000/health | Kiểm tra backend đang chạy (trả `"status":"ok"`) |
| http://127.0.0.1:8000/docs | Tài liệu và thử API |
| http://127.0.0.1:8000/led/?dau=1 · `?dau=2` | Bảng LED đầu cầu 1 · đầu cầu 2 |
| http://127.0.0.1:8000/led/hai-man-hinh.html | Hai bảng LED song song |

Muốn camera đầu cầu 2, mở thêm một cửa sổ và chạy `python ai_engine/camera_bridge.py --camera-id 2 --source 1`. Dừng chương trình bằng **Ctrl+C** (backend, web) hoặc phím **Q** (cửa sổ camera).

## 4. Tài khoản đăng nhập

| Tài khoản | Mật khẩu | Vai trò |
| --- | --- | --- |
| `admin` | `admin123` | Quản trị viên |

Backend chỉ tạo tài khoản này khi cơ sở dữ liệu **chưa có tài khoản nào**. Lần đăng nhập đầu, web bắt đổi mật khẩu (tối thiểu 6 ký tự). Sau đó Quản trị viên tạo tài khoản **Quản lý** và **Người trực** trong trang **Tài khoản**. Mỗi vai trò thấy menu khác nhau.

Nếu dùng Supabase chung của nhóm, `admin` đã tồn tại với mật khẩu đã đổi: hỏi người quản trị nhóm, hoặc dùng SQLite riêng (mục 6) để có lại `admin / admin123`.

## 5. Chạy camera

### Nguồn video (`--source`)

| Nguồn | Ví dụ |
| --- | --- |
| Webcam laptop / USB | `--source 0`, `--source 1`, `--source 2` |
| Tệp video | `--source video\face-demographics-walking.mp4` |
| Camera IP (RTSP) | `--source rtsp://user:pass@192.168.1.20:554/stream1` |
| Điện thoại (IP Webcam / DroidCam) | `--source phone:192.168.1.5` · `--source droidcam:192.168.1.5` |

Không biết webcam số mấy: chạy `python tools/tim_camera.py` (thử số 0 đến 5 và lưu ảnh chụp thử), hoặc thử một nguồn cụ thể: `python tools/tim_camera.py rtsp://...`. Cách nối camera điện thoại, camera IP: [docs/CAMERA_NGOAI.md](docs/CAMERA_NGOAI.md).

Khi chạy bằng tệp video, camera xử lý y như camera thật (vẽ vạch, đếm vào/ra, nhận diện, gửi về backend nên trang Tổng quan thay đổi). Hết video thì chương trình tự thoát.

### Vạch đếm

Vạch của mỗi camera lưu ở `ai_engine/config/line_cam1.json` và `line_cam2.json` (không đưa lên Git). Chưa có tệp thì dùng vạch ngang giữa hình, phía cầu là nửa dưới.

Trong cửa sổ camera:

| Phím | Tác dụng |
| --- | --- |
| **L** hoặc chuột phải | Kẻ lại vạch: bấm 2 đầu vạch, rồi bấm 1 điểm ở **phía cầu** |
| **R** | Về vạch mặc định |
| **Q** hoặc **Esc** | Thoát |

Video mẫu đã có sẵn vạch kẻ đúng. Chép vào cấu hình camera trước khi chạy:

```powershell
New-Item -ItemType Directory -Force ai_engine\config
Copy-Item sample_data\line_walking.json ai_engine\config\line_cam1.json
python ai_engine/camera_bridge.py --camera-id 1 --source video\face-demographics-walking.mp4
```

| Video mẫu (`video/`) | Tệp vạch (`sample_data/`) |
| --- | --- |
| `face-demographics-walking.mp4` | `line_walking.json` |
| `worker-zone-detection.mp4` | `line_worker.json` |
| `thua.mp4`, `vua.mp4`, `dong.mp4` | `eval_counting_line.json` |

### Tùy chọn camera

| Cờ | Tác dụng |
| --- | --- |
| `--camera-id 1` / `2` | Bắt buộc. Đầu cầu 1 hay 2. Chỉ camera 1 gửi mức cảnh báo Vàng/Đỏ |
| `--api http://IP:8000` | Địa chỉ backend khi chạy nhiều máy |
| `--api-key KHOA` | Khi backend đặt `SMARTCAU_API_KEY` |
| `--no-demographics` | Chỉ đếm người, không đoán giới tính/tuổi/nguồn khách (nhanh hơn) |
| `--no-origin` | Bỏ ước lượng **Trong nước/châu Á** – **Quốc tế** |
| `--no-stream` | Không gửi hình trực tiếp lên trang Camera của web |
| `--no-alerts` | Camera 1 không gửi mức cảnh báo |
| `--group-size 10` | Số người tối thiểu để tính là một đoàn khách |
| `--cam-res 1280x720` | Độ phân giải xin từ webcam |
| `--model`, `--conf`, `--imgsz`, `--max-width`, `--tracker` | Cấu hình YOLO (mặc định `yolov8n-pose.pt`, `conf=0.35`, `imgsz=640`) |

Nhận diện tuổi, giới tính dùng InsightFace (ONNX Runtime). Nhãn nguồn khách dùng DeepFace. Nếu bộ nhận diện không khởi tạo được, camera vẫn đếm người bình thường. Chi tiết và hạn chế đã biết: [docs/AI_CAI_THIEN.md](docs/AI_CAI_THIEN.md).

Mất kết nối backend không làm mất số liệu: camera giữ dữ liệu trong `ai_engine/outbox/` và tự gửi bù khi backend chạy lại.

## 6. Thử không cần camera

Dùng cơ sở dữ liệu SQLite riêng để không ghi đè dữ liệu thật. Trong **cửa sổ backend**:

```powershell
$env:SMARTCAU_DATABASE_URL = "sqlite:///backend/demo.db"
$env:SMARTCAU_DISABLE_SCHEDULER = "1"
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Các lệnh dưới chạy ở cửa sổ khác. Công cụ nào ghi dữ liệu thì phải đặt **cùng** `SMARTCAU_DATABASE_URL` trong cửa sổ đó (`tao_du_lieu_mau.py` ghi thẳng vào CSDL, các công cụ còn lại gửi qua backend).

| Mục đích | Lệnh |
| --- | --- |
| Gửi lượt vào/ra mẫu (xem ở trang **Lượt qua cầu**) | `python tools/simulate_bridge.py` |
| Gửi 200 lượt ngẫu nhiên | `python tools/simulate_bridge.py --random 200` |
| Diễn tập cảnh báo Xanh → Vàng → Đỏ → hết quá tải | `python tools/demo_kich_ban.py` |
| Giữ Đỏ 90 giây, mỗi bước 1 giây | `python tools/demo_kich_ban.py --giu-do 90 --nhanh` |
| Dừng ở mức Đỏ | `python tools/demo_kich_ban.py --khong-ha` |
| Kịch bản UAT sức chứa 4 | `python tools/demo_kich_ban.py --bat-dau 0 --dinh 5 --giu-do 60 --ket-thuc 2` |
| Camera 1 thật đang chạy, chỉ gửi lượt | thêm `--chi-luot` vào lệnh trên |
| Xem trước dữ liệu mẫu 30 ngày | `python tools/tao_du_lieu_mau.py` |
| Nạp dữ liệu mẫu 30 ngày + hôm nay (cho Dự báo, Báo cáo) | `python tools/tao_du_lieu_mau.py --ghi --hom-nay` |
| Gỡ dữ liệu mẫu | `python tools/tao_du_lieu_mau.py --xoa` |

Quy tắc cảnh báo (sức chứa mặc định 20): **Vàng** khi đạt 75% sức chứa (15 người), **Đỏ** khi vượt sức chứa liên tục 15 giây, hết Đỏ khi về dưới ngưỡng Vàng liên tục 15 giây. Ngoài giờ hoạt động tin Vàng không được gửi, nên khi thử hãy đặt giờ mở cửa bao trùm giờ hiện tại trong trang **Ngưỡng & giờ hoạt động**. Trong lúc Đỏ, bấm **Đã xử lý** ở trang **Trực ca & sự cố**.

## 7. Chạy trên nhiều máy

1. **Máy chủ** chạy backend (lệnh ở mục 3 đã có `--host 0.0.0.0`) và web mở cho mạng LAN:
   ```powershell
   python -m streamlit run frontend/app.py --server.address 0.0.0.0 --server.port 8501
   ```
   Xem IP máy chủ bằng `ipconfig` (dòng IPv4). Mở cổng 8000 và 8501 trên tường lửa Windows nếu máy khác không vào được.
2. **Máy camera** (cùng Wi-Fi) kiểm tra kết nối rồi chạy camera:
   ```powershell
   python tools/kiem_tra_mang.py http://IP_MAY_CHU:8000
   python ai_engine/camera_bridge.py --camera-id 2 --source 0 --api http://IP_MAY_CHU:8000
   ```
3. **Máy xem** mở `http://IP_MAY_CHU:8501` (web) và `http://IP_MAY_CHU:8000/led/?dau=1` (bảng LED, bấm **F11** toàn màn hình).

Hướng dẫn đầy đủ: [docs/TRIEN_KHAI_NHIEU_MAY.md](docs/TRIEN_KHAI_NHIEU_MAY.md).

**Kiểm tra trước buổi demo**: `python tools/kiem_tra_may.py` (thêm `--camera 0` để thử mở webcam, `--api http://IP_MAY_CHU:8000` khi backend ở máy khác, `--fix` để tự sửa OpenCV). Lệnh in Đạt/Lỗi kèm cách sửa cho Python, OpenCV, YOLO, InsightFace, DeepFace, cơ sở dữ liệu (độ trễ), backend, web, vạch kẻ và dữ liệu chờ gửi bù.

## 8. Kiểm thử

### Kiểm thử tự động

```powershell
$env:PYTHON_DOTENV_DISABLED = "1"
$env:GOOGLE_SHEETS_CREDENTIALS_FILE = "config/pytest-no-credentials.json"
python -m pytest tests -q
```

Hai biến môi trường tách lần chạy khỏi `.env` và Google Sheets của máy (bộ test API dùng SQLite trong bộ nhớ, không cần backend chạy). Kết quả đúng: `107 passed`. Chạy một tệp: `python -m pytest tests/test_api.py -q`.

### Xem và đo độ chính xác AI

| Mục đích | Lệnh |
| --- | --- |
| Xem đếm qua vạch trên video (không gửi về backend, không nhận diện tuổi/giới) | `python tools/xem_dem_video.py video/worker-zone-detection.mp4 --line sample_data/line_worker.json` |
| Kẻ vạch cho video mới | `python tools/ke_vach_video.py video/ten_video.mp4 --out sample_data/line_moi.json` |
| Xem lại vạch đã kẻ | `python tools/ke_vach_video.py video/worker-zone-detection.mp4 --check sample_data/line_worker.json` |
| Đo sai số đếm (3 video mật độ khác nhau) | `python tools/eval_counting.py --truth sample_data/eval_counting.csv` |
| Đo sai số đếm (2 video Sprint 5) | `python tools/eval_counting.py --truth sample_data/eval_counting_s5.csv` |
| Đo nhận diện trên FairFace | `python tools/eval_demographics.py --dataset fairface --images D:/fairface --labels D:/fairface/fairface_label_val.csv --limit 2000` |
| Đo nhận diện trên UTKFace | `python tools/eval_demographics.py --dataset utkface --images D:/UTKFace --limit 2000` |
| Đo độ trễ cảnh báo | `python tools/do_tre_canh_bao.py --trials 20 --out do_tre_canh_bao.csv` |

Phím trong `xem_dem_video.py`: **Space** tạm dừng, **Q** thoát. Trong `ke_vach_video.py`: bấm 2 đầu vạch rồi 1 điểm phía cầu, **S/Enter** lưu, **R** kẻ lại, **Q** thoát. Đổi `D:/fairface`, `D:/UTKFace` thành nơi bạn giải nén bộ ảnh.

CSV đếm tay cho `eval_counting.py` có cột `video,true_in,true_out,line`: đường dẫn video tính từ **thư mục chứa CSV** (ví dụ `../video/vua.mp4`), đường dẫn vạch tính từ **thư mục gốc**. Kết quả ghi ra `<tên CSV>_ketqua.md`, `.csv` và `_events.csv` cạnh CSV, nên chạy lại trên `sample_data/` sẽ ghi đè kết quả đã nộp: muốn giữ thì thêm `--out ten_khac` (không có đuôi). `eval_demographics.py` ghi `ketqua_nhan_dien_<bộ ảnh>.md`, `.csv` và `_chitiet.csv` (từng ảnh) vào thư mục ảnh, đổi bằng `--out`.

| Chỉ tiêu | Mục tiêu | Kết quả đã đo |
| --- | --- | --- |
| Đếm lượt qua vạch (NFR-02) | Sai số ≤ 10% khi nghiệm thu | [sample_data/eval_counting_ketqua.md](sample_data/eval_counting_ketqua.md) |
| Giới tính (FR-09) | ≥ 85% | 85,7% UTKFace, 77,5% FairFace |
| Nhóm tuổi | ≥ 55% đúng nhóm | 36,6% / 33,8% (hạn chế đã biết) |

Chi tiết: [FairFace](sample_data/ketqua_nhan_dien_fairface.md), [UTKFace](sample_data/ketqua_nhan_dien_utkface.md), [hạn chế đã biết](docs/AI_CAI_THIEN.md).

## 9. Công cụ quản trị dữ liệu

| Mục đích | Lệnh |
| --- | --- |
| Chuyển dữ liệu `backend/smartcau.db` sang Supabase (chạy trước lần khởi động backend đầu tiên trên CSDL đích) | `python tools/migrate_sqlite_to_pg.py` |
| Đồng bộ báo cáo lên Google Sheets | `python tools/google_sheets_sync.py --sheet-id ID_SHEET --creds duong_dan_service_account.json` |
| Đo độ trễ CSDL (web chậm khi dùng Supabase) | `python tools/kiem_tra_may.py` → dòng "Cơ sở dữ liệu", dưới 60 ms là tốt |

Web chậm thường do dự án Supabase đặt ở vùng xa: tạo dự án ở **Southeast Asia (Singapore)**. Thêm về CSDL: [docs/database/README.md](docs/database/README.md).

## 10. Telegram và báo cáo tự động

Quản trị viên nhập token bot và chọn loại tin cho từng người nhận trong trang **Người nhận cảnh báo**. Bot có `/menu` và các lệnh `/tinhhinh`, `/homnay`, `/bieudo`, `/dubao`, `/cocau`, `/tuan`, `/suco`, `/camera`, `/baocao [ngày] [đến ngày]`. Backend tự lập báo cáo ngày sau giờ đóng cửa và báo cáo tuần vào thứ Hai (tắt bằng `SMARTCAU_DISABLE_SCHEDULER=1`). Hướng dẫn từng trang web: [docs/GHI_CHU_GIAO_DIEN.md](docs/GHI_CHU_GIAO_DIEN.md).

## 11. Lỗi thường gặp

| Hiện tượng | Cách sửa |
| --- | --- |
| Camera báo `The function is not implemented` hoặc không mở cửa sổ | `python tools/sua_opencv.py` |
| Camera báo không kết nối được máy chủ | Backend chưa chạy hoặc sai IP. Chạy `python tools/kiem_tra_mang.py http://IP_MAY_CHU:8000` |
| `ModuleNotFoundError: No module named 'backend'` | Đang đứng sai thư mục. `cd` về thư mục gốc dự án rồi chạy lại |
| `ModuleNotFoundError` khác | Chưa kích hoạt `.venv`. Chạy `.venv\Scripts\Activate.ps1` |
| Backend báo `tenant/user not found` (Supabase) | Dự án Supabase bị tạm dừng hoặc chuỗi kết nối cũ: bật lại dự án, chép lại connection string vào `.env` |
| Đăng nhập `admin / admin123` không được | CSDL đã có tài khoản. Xem mục 4 |
| Chữ trên cửa sổ camera không có dấu | Đặt `$env:SMARTCAU_FONT = "C:\Windows\Fonts\arial.ttf"` trước khi chạy camera |
| Thấy vạch nhưng không có tuổi/giới tính | `xem_dem_video.py` không nhận diện. Dùng `camera_bridge.py --source <video>` |

## Cấu trúc mã nguồn

| Thư mục | Nội dung |
| --- | --- |
| `ai_engine/` | Camera, theo dõi người, đếm qua vạch, tính cảnh báo, nhận diện khách |
| `backend/` | API FastAPI (`routers/`), mô hình dữ liệu, bot Telegram, báo cáo, bảng LED (`led_display/`) |
| `frontend/` | Web Streamlit (`app.py`, `views/`) |
| `tools/` | Công cụ demo, kiểm tra máy/mạng, đo AI, chuyển dữ liệu |
| `tests/` | Kiểm thử tự động (pytest) |
| `sample_data/`, `video/` | Vạch mẫu, CSV đếm tay, kết quả đo, video thử |
| `media/`, `docs/` | Mascot và phông nền LED, tài liệu thiết kế |

Tài liệu thêm: [tổng quan mã nguồn](docs/TONG_QUAN_MA_NGUON.md), [hợp đồng API](docs/API_CONTRACT.md), [phân công module](docs/PHAN_CONG.md).
