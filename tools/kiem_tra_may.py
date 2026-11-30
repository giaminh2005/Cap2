"""
tools/kiem_tra_may.py  —  Kiem tra 1 luot moi thu TRUOC KHI DEMO / truoc ca truc
================================================================================
In bang Dat / Canh bao / Loi kem CACH SUA cho tung muc:
    Python, OpenCV (co cua so), mo hinh YOLO, InsightFace ONNX, DeepFace (nguon khach),
    co so du lieu (do tre qua mang), may chu backend, web, camera, vach ke, hop thu cho (du lieu chua gui bu).

CHAY (trong .venv, o thu muc Cap2):
    python tools/kiem_tra_may.py                       # may chu chay tren chinh may nay
    python tools/kiem_tra_may.py --api http://192.168.1.10:8000 --camera 0 --camera 1
    python tools/kiem_tra_may.py --fix                 # OpenCV hong thi tu sua luon
Ket qua: ma thoat 0 = san sang, 1 = con LOI can sua.
"""

import argparse
import importlib.util
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AI = os.path.join(ROOT, "ai_engine")
sys.path.insert(0, AI)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

OK, WARN, FAIL = "ĐẠT", "CẢNH BÁO", "LỖI"
ICON = {OK: "✅", WARN: "⚠️ ", FAIL: "❌"}


class Report:
    def __init__(self):
        self.rows = []

    def add(self, name, status, detail="", fix=""):
        self.rows.append((name, status, detail, fix))
        print(f"{ICON[status]} {name:<26} {status:<9} {detail}")
        if fix and status != OK:
            print(f"   👉 {fix}")

    def summary(self):
        n_fail = sum(1 for r in self.rows if r[1] == FAIL)
        n_warn = sum(1 for r in self.rows if r[1] == WARN)
        print("\n" + "=" * 70)
        if n_fail:
            print(f"❌ CHƯA SẴN SÀNG: {n_fail} lỗi, {n_warn} cảnh báo. Sửa các mục ❌ ở trên rồi chạy lại.")
        elif n_warn:
            print(f"✅ CHẠY ĐƯỢC, còn {n_warn} cảnh báo (không bắt buộc sửa).")
        else:
            print("✅ MỌI THỨ SẴN SÀNG. Chúc demo suôn sẻ!")
        return 1 if n_fail else 0


def _has(mod):
    return importlib.util.find_spec(mod) is not None


def _http_json(url, timeout=3.0):
    t0 = time.time()
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8") or "null"), (time.time() - t0) * 1000


# ------------------------------------------------------------------ tung muc
def check_python(rep):
    v = sys.version_info
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    detail = f"{v.major}.{v.minor}.{v.micro}" + (" (.venv)" if in_venv else " (KHÔNG ở trong .venv)")
    if not (3, 10) <= (v.major, v.minor) <= (3, 12):
        rep.add("Python", WARN, detail, "Khuyến nghị Python 3.10–3.12 (TensorFlow/DeepFace ổn định nhất).")
    elif not in_venv:
        rep.add("Python", WARN, detail, "Chạy .venv\\Scripts\\Activate.ps1 trước.")
    else:
        rep.add("Python", OK, detail)


def check_opencv(rep, fix):
    try:
        import sua_opencv
    except Exception as e:      # pragma: no cover
        rep.add("OpenCV", FAIL, str(e))
        return
    found = sua_opencv.installed()
    detail = ", ".join(f"{k} {v}" for k, v in found.items()) or "chưa cài"
    if found and sua_opencv.is_healthy(found):
        rep.add("OpenCV (cửa sổ camera)", OK, detail)
        return
    if fix:
        print("   … đang sửa OpenCV")
        if sua_opencv.fix() and sua_opencv.is_healthy(sua_opencv.installed()):
            rep.add("OpenCV (cửa sổ camera)", OK, "đã tự sửa xong")
            return
    rep.add("OpenCV (cửa sổ camera)", FAIL, detail, "Chạy: python tools/sua_opencv.py")


def check_yolo(rep):
    if not _has("ultralytics"):
        rep.add("YOLO (đếm người)", FAIL, "chưa cài ultralytics", "pip install -r requirements.txt")
        return
    w = [p for p in ("yolov8n-pose.pt", os.path.join(AI, "yolov8n-pose.pt")) if os.path.exists(p)]
    if w:
        rep.add("YOLO (đếm người)", OK, f"ultralytics + {os.path.basename(w[0])}")
    else:
        rep.add("YOLO (đếm người)", WARN, "chưa có yolov8n-pose.pt",
                "Lần chạy camera đầu sẽ tự tải (~7 MB), cần mạng.")


def check_insightface(rep):
    if not _has("onnxruntime"):
        rep.add("InsightFace (giới tính/tuổi)", FAIL, "chưa cài onnxruntime", "pip install onnxruntime")
        return
    import insight_face
    miss = [n for n in ("det_500m.onnx", "genderage.onnx") if not insight_face._find(n)]
    if miss:
        rep.add("InsightFace (giới tính/tuổi)", WARN, "thiếu " + ", ".join(miss),
                "Lần chạy camera đầu tự tải buffalo_s.zip (~120 MB), cần mạng.")
        return
    t0 = time.time()
    ok = insight_face.load()
    if ok:
        rep.add("InsightFace (giới tính/tuổi)", OK, f"nạp mô hình {(time.time() - t0) * 1000:.0f} ms")
    else:
        rep.add("InsightFace (giới tính/tuổi)", FAIL, str(insight_face.last_error()),
                "Xoá thư mục buffalo_s rồi chạy lại camera để tải lại.")
    cal = os.path.join(AI, "calibration", "age_calibration.json")
    if os.path.exists(cal):
        try:
            with open(cal, encoding="utf-8") as f:
                pts = json.load(f).get("points") or []
            kind = f"bảng {len(pts)} điểm" if pts else "hệ số tuyến tính"
            rep.add("Hiệu chỉnh tuổi", OK, f"{os.path.relpath(cal, ROOT)} ({kind})")
        except ValueError:
            rep.add("Hiệu chỉnh tuổi", WARN, "tệp hỏng", "git checkout ai_engine/calibration/age_calibration.json")
    else:
        rep.add("Hiệu chỉnh tuổi", WARN, "không có tệp", "git pull để lấy bảng hiệu chỉnh có sẵn.")


def check_deepface(rep, no_origin):
    if no_origin:
        rep.add("DeepFace (nguồn khách)", OK, "bỏ qua (--no-origin)")
        return
    if not (_has("deepface") and _has("tensorflow")):
        rep.add("DeepFace (nguồn khách)", WARN, "chưa cài → không có Trong nước/Quốc tế",
                "pip install deepface tf-keras tensorflow  rồi  python tools/sua_opencv.py")
        return
    w = os.path.join(os.path.expanduser("~"), ".deepface", "weights", "race_model_single_batch.h5")
    if os.path.exists(w):
        rep.add("DeepFace (nguồn khách)", OK, f"mô hình chủng tộc {os.path.getsize(w) / 1e6:.0f} MB")
    else:
        rep.add("DeepFace (nguồn khách)", WARN, "chưa tải mô hình chủng tộc",
                "Lần chạy camera đầu tự tải ~537 MB; nên chạy thử 1 lần khi có mạng tốt trước buổi demo.")


def check_backend(rep, api):
    try:
        d, ms = _http_json(api.rstrip("/") + "/health")
        if (d or {}).get("status") == "ok":
            rep.add("Máy chủ backend", OK, f"{api} ({ms:.0f} ms)")
        else:
            rep.add("Máy chủ backend", FAIL, f"trả lời lạ: {d}")
            return
    except (urllib.error.URLError, OSError, ValueError) as e:
        rep.add("Máy chủ backend", FAIL, f"{api}: {getattr(e, 'reason', e)}",
                "Mở PowerShell khác: uvicorn backend.main:app --host 0.0.0.0 --port 8000")
        return
    try:
        cams, _ = _http_json(api.rstrip("/") + "/bridge/cameras")
        on = [str(c["camera_id"]) for c in cams or [] if c.get("online")]
        rep.add("Camera đang gửi về", OK if on else WARN, ("camera " + ", ".join(on)) if on else "chưa camera nào",
                "Chạy python ai_engine/camera_bridge.py --camera-id 1 --source 0")
    except (urllib.error.URLError, OSError, ValueError):
        pass


def db_round_trip(url: str, n: int = 5):
    """(ms mo ket noi, ms trung vi 1 truy van SELECT 1) toi CSDL."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.pool import NullPool
    args = {"connect_timeout": 8} if url.startswith("postgresql") else {}
    eng = create_engine(url, poolclass=NullPool, connect_args=args)
    try:
        t0 = time.time()
        with eng.connect() as c:
            connect_ms = (time.time() - t0) * 1000
            times = []
            for _ in range(n):
                t = time.time()
                c.execute(text("SELECT 1"))
                times.append((time.time() - t) * 1000)
        return connect_ms, sorted(times)[len(times) // 2]
    finally:
        eng.dispose()


def check_database(rep):
    try:
        from dotenv import load_dotenv
        load_dotenv(os.path.join(ROOT, ".env"))
    except ImportError:
        pass
    url = os.environ.get("SMARTCAU_DATABASE_URL", "")
    if not url or url.startswith("sqlite"):
        rep.add("Cơ sở dữ liệu", OK, "SQLite trên máy này (nhanh, không qua mạng)")
        return
    host = url.split("@", 1)[-1].split("/", 1)[0]
    try:
        connect_ms, q_ms = db_round_trip(url)
    except Exception as e:
        rep.add("Cơ sở dữ liệu", FAIL, f"{host}: {str(e).splitlines()[0][:120]}",
                "Kiểm tra SMARTCAU_DATABASE_URL trong .env, mạng Internet, và dự án Supabase có bị tạm dừng (Paused) không.")
        return
    detail = f"{host} · mở kết nối {connect_ms:.0f} ms · 1 truy vấn {q_ms:.0f} ms"
    if q_ms <= 60:
        rep.add("Cơ sở dữ liệu", OK, detail)
    else:
        rep.add("Cơ sở dữ liệu", WARN, detail + f" (1 trang web ~15 truy vấn ≈ {q_ms * 15 / 1000:.1f} giây)",
                "CSDL ở xa: tạo dự án Supabase vùng Southeast Asia (Singapore) rồi chuyển dữ liệu, "
                "hoặc dùng mạng ổn định hơn. Xem docs/TONG_QUAN_MA_NGUON.md mục 8.")


def check_web(rep, web):
    try:
        with urllib.request.urlopen(web, timeout=3) as r:
            rep.add("Web quản lý (Streamlit)", OK if r.status == 200 else WARN, web)
    except (urllib.error.URLError, OSError) as e:
        rep.add("Web quản lý (Streamlit)", WARN, f"{web}: {getattr(e, 'reason', e)}",
                "streamlit run frontend/app.py  (chỉ cần trên máy xem/quản lý)")


def check_cameras(rep, sources):
    if not sources:
        return
    try:
        import cv2
    except Exception as e:
        rep.add("Camera", FAIL, str(e), "python tools/sua_opencv.py")
        return
    for s in sources:
        src = int(s) if str(s).isdigit() else s
        cap = cv2.VideoCapture(src, cv2.CAP_DSHOW) if isinstance(src, int) and os.name == "nt" else cv2.VideoCapture(src)
        ok, frame = (cap.read() if cap.isOpened() else (False, None))
        cap.release()
        if ok and frame is not None:
            h, w = frame.shape[:2]
            rep.add(f"Camera nguồn {s}", OK, f"đọc được khung {w}x{h}")
        else:
            rep.add(f"Camera nguồn {s}", FAIL, "không đọc được hình",
                    "Đóng Zoom/Teams/app camera khác; dò số đúng: python tools/tim_camera.py")


def check_lines(rep):
    cfg = os.path.join(AI, "config")
    for cam in (1, 2):
        p = os.path.join(cfg, f"line_cam{cam}.json")
        if os.path.exists(p):
            rep.add(f"Vạch kẻ camera {cam}", OK, os.path.relpath(p, ROOT))
        else:
            rep.add(f"Vạch kẻ camera {cam}", WARN, "dùng vạch mặc định (ngang giữa hình)",
                    "Mở camera, bấm L, kẻ vạch vuông góc hướng đi.")


def check_outbox(rep):
    d = os.path.join(AI, "outbox")
    files = [f for f in os.listdir(d) if f.endswith(".jsonl")] if os.path.isdir(d) else []
    n = 0
    for f in files:
        with open(os.path.join(d, f), encoding="utf-8") as fh:
            n += sum(1 for line in fh if line.strip())
    if n:
        rep.add("Dữ liệu chờ gửi bù", WARN, f"{n} bản tin ({', '.join(files)})",
                "Bật backend rồi chạy camera: dữ liệu sẽ tự gửi bù.")
    else:
        rep.add("Dữ liệu chờ gửi bù", OK, "không có")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Kiểm tra máy trước khi demo SmartCau")
    ap.add_argument("--api", default=os.environ.get("SMARTCAU_API", "http://127.0.0.1:8000"))
    ap.add_argument("--web", default="http://127.0.0.1:8501")
    ap.add_argument("--camera", action="append", default=[], metavar="NGUON",
                    help="Thử mở camera (số thiết bị / URL). Dùng nhiều lần cho nhiều camera.")
    ap.add_argument("--no-origin", action="store_true", help="Camera chạy --no-origin: bỏ kiểm tra DeepFace")
    ap.add_argument("--fix", action="store_true", help="OpenCV hỏng thì tự sửa luôn")
    args = ap.parse_args(argv)

    print("SmartCau · KIỂM TRA MÁY TRƯỚC KHI DEMO\n" + "=" * 70)
    rep = Report()
    check_python(rep)
    check_opencv(rep, args.fix)
    check_yolo(rep)
    check_insightface(rep)
    check_deepface(rep, args.no_origin)
    check_database(rep)
    check_backend(rep, args.api)
    check_web(rep, args.web)
    check_cameras(rep, args.camera)
    check_lines(rep)
    check_outbox(rep)
    return rep.summary()


if __name__ == "__main__":
    sys.exit(main())
