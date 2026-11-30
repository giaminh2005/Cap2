"""
tools/eval_counting.py  —  Do sai so DEM NGUOI de nghiem thu NFR-02 / O2 (Sprint 0 Bang 8)
==========================================================================================
Chay CUNG thuat toan voi camera that (YOLO tracking + vach ke LineCrossingCounter)
tren cac doan video thu, so voi so DEM TAY.

    NFR-02: sai so <= 15% o MVP, <= 10% khi nghiem thu thuc te.
    Sprint 0 Bang 8: it nhat 3 doan video voi mat do khac nhau.

1) Che do LUOT QUA VACH (mac dinh) - tep CSV:
       video,true_in,true_out,line
       ../video/thua.mp4,23,19,
       ../video/dong.mp4,61,55,ai_engine/config/line_cam1.json
   (cot line de trong = vach mac dinh ngang giua hinh, phia cau = nua duoi)

2) Che do SO NGUOI TRONG KHUNG HINH (--presence) - tep CSV:
       video,second,true_count
       video/dong.mp4,10,14
       video/dong.mp4,40,22
   So nguoi YOLO phat hien tai giay do so voi so dem tay tren khung hinh dung yen.

CHAY (tu thu muc goc):
    python tools/eval_counting.py --truth sample_data/eval_counting.csv
    python tools/eval_counting.py --truth sample_data/eval_counting.csv --no-demographics
    python tools/eval_counting.py --truth sample_data/eval_presence.csv --presence
Dung cac tham so --model, --conf, --imgsz, --max-width, --tracker giong lenh camera.
Chay nhanh hon: --buoc-khung 3 (chi xu ly 1/3 so khung; video 60 khung/giay -> 20 khung/giay, gan voi
camera that). Do tren worker-zone-detection.mp4: buoc 1, 2, 3, 4 cho cung moc vao/ra, nhanh hon ~3 lan.
Ket qua gom .md, .csv va _events.csv (moc video cho tung luot qua vach).
"""

import argparse
import csv
import os
import sys
from datetime import datetime

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "ai_engine"))

from line_crossing import LineCrossingCounter, foot_point
from person_tracking import (
    DEFAULT_CONF, DEFAULT_IMGSZ, DEFAULT_MAX_WIDTH, DEFAULT_TRACKER,
    add_tracking_arguments, model_for_camera, prepare_frame, track_people, tracked_boxes,
)

MVP_LIMIT, ACCEPT_LIMIT = 15.0, 10.0
EVENT_FIELDS = ("video", "frame", "second", "direction", "track_id")


def error_pct(pred: int, true: int) -> float:
    """Sai so tuong doi (%) so voi dem tay. true = 0 -> 0% neu pred = 0, nguoc lai 100%."""
    if true == 0:
        return 0.0 if pred == 0 else 100.0
    return abs(pred - true) / true * 100


def summarize(rows, keys):
    """rows: list dict co cac cot pred_<k>, true_<k>. Tra ve sai so tong hop moi khoa
    (sai so tren TONG so luot, va trung binh sai so tung video) + ket luan dat/khong dat."""
    out = {}
    for k in keys:
        tp = sum(r[f"pred_{k}"] for r in rows)
        tt = sum(r[f"true_{k}"] for r in rows)
        per = [error_pct(r[f"pred_{k}"], r[f"true_{k}"]) for r in rows]
        out[k] = {"pred": tp, "true": tt, "total_error_pct": round(error_pct(tp, tt), 1),
                  "mean_error_pct": round(sum(per) / len(per), 1) if per else 0.0,
                  "max_error_pct": round(max(per), 1) if per else 0.0}
    worst = max((v["mean_error_pct"] for v in out.values()), default=0.0)
    out["verdict"] = {"mvp_pass": worst <= MVP_LIMIT, "acceptance_pass": worst <= ACCEPT_LIMIT,
                      "worst_mean_error_pct": worst, "n_videos": len({r["video"] for r in rows})}
    return out


def _resolve(path, base):
    return path if os.path.isabs(path) else os.path.normpath(os.path.join(base, path))


def _relative_path(path, base):
    try:
        return os.path.relpath(path, base).replace(os.sep, "/")
    except ValueError:  # Windows: video và báo cáo có thể nằm trên hai ổ đĩa
        return path


def count_crossings(video, line_file, model_name, conf=DEFAULT_CONF, *, imgsz=DEFAULT_IMGSZ,
                    max_width=DEFAULT_MAX_WIDTH, tracker=DEFAULT_TRACKER, events=None, step=1):
    import cv2
    from ultralytics import YOLO

    # Mỗi video có một model mới để ID và trạng thái tracker bắt đầu lại.
    model = YOLO(model_name)
    line = LineCrossingCounter.load(line_file) if line_file else LineCrossingCounter()
    cap = cv2.VideoCapture(video)
    counts = {"in": 0, "out": 0}
    try:
        if not cap.isOpened():
            raise RuntimeError(f"Không mở được video {video}")
        fps = cap.get(cv2.CAP_PROP_FPS) or 15
        frame_i = 0
        while True:
            for _ in range(max(1, step) - 1):   # --buoc-khung: bo qua khung, grab khong giai ma anh
                if cap.grab():
                    frame_i += 1
            ok, frame = cap.read()
            if not ok:
                break
            second = frame_i / fps
            frame = prepare_frame(frame, max_width)
            results = track_people(model, frame, conf=conf, imgsz=imgsz, tracker=tracker)
            h, w = frame.shape[:2]
            for tid, box in tracked_boxes(results):
                direction = line.update(tid, foot_point(box, w, h), second)
                if direction is None:
                    continue
                counts[direction] += 1
                if events is not None:
                    events.append({"video": video, "frame": frame_i, "second": f"{second:.3f}",
                                   "direction": direction, "track_id": tid})
            frame_i += 1
    finally:
        cap.release()
    return counts["in"], counts["out"]


def count_presence(video, second, model, conf=0.4, *, imgsz=DEFAULT_IMGSZ, max_width=0):
    import cv2
    cap = cv2.VideoCapture(video)
    cap.set(cv2.CAP_PROP_POS_MSEC, float(second) * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"Không đọc được giây {second} của {video}")
    frame = prepare_frame(frame, max_width)
    return len(model(frame, classes=[0], conf=conf, imgsz=imgsz, verbose=False)[0].boxes)


def write_report(path_base, mode, rows, summary, model_name, *, tracking=None, events=None):
    keys = ["in", "out"] if mode == "crossing" else ["count"]
    with open(path_base + ".csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    events_name = None
    if events is not None:
        events_path = path_base + "_events.csv"
        with open(events_path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=EVENT_FIELDS)
            w.writeheader()
            w.writerows(events)
        events_name = os.path.basename(events_path)
    v = summary["verdict"]
    lines = ["# Kết quả đo sai số đếm người (NFR-02)", "",
             f"- Thời điểm: {datetime.now():%H:%M %d/%m/%Y} · mô hình: `{model_name}` · chế độ: "
             f"{'lượt qua vạch' if mode == 'crossing' else 'số người trong khung hình'}",
             f"- Số video: {v['n_videos']} (Sprint 0 yêu cầu ≥ 3 video mật độ khác nhau)"]
    if tracking is not None:
        lines.append(f"- Cấu hình YOLO: `conf={tracking.conf}`, `imgsz={tracking.imgsz}`, "
                     f"`max_width={tracking.max_width}` (0 = giữ nguyên khung hình).")
        if getattr(tracking, "buoc_khung", 1) > 1:
            lines.append(f"- Chỉ xử lý 1 trong {tracking.buoc_khung} khung hình (`--buoc-khung {tracking.buoc_khung}`).")
        if mode == "crossing":
            tracker = _relative_path(tracking.tracker, ROOT) if os.path.isabs(tracking.tracker) else tracking.tracker
            lines.append(f"- Tracker: `{tracker}`. Các kết quả dùng vạch của từng video trong CSV đếm tay.")
    if events_name is not None:
        lines.append(f"- [Mốc từng lượt qua vạch](<{events_name}>). Cột `second` tính từ đầu video theo FPS, "
                     "`frame` bắt đầu từ 0, `track_id` có phạm vi trong từng clip.")
    lines += ["", "| Video | " + " | ".join(f"Đếm tay {k} | Hệ thống {k} | Sai số {k}" for k in keys) + " |",
              "|---|" + "---|---|---|" * len(keys)]
    for r in rows:
        name = os.path.basename(r["video"]) + (f" @ {r['second']}s" if "second" in r else "")
        lines.append(f"| {name} | " + " | ".join(
            f"{r[f'true_{k}']} | {r[f'pred_{k}']} | {error_pct(r[f'pred_{k}'], r[f'true_{k}']):.1f}%" for k in keys) + " |")
    lines += ["", "| Chỉ số | " + " | ".join(keys) + " |", "|---|" + "---|" * len(keys)]
    for label, key in (("Sai số trên tổng", "total_error_pct"), ("Sai số trung bình mỗi video", "mean_error_pct"),
                       ("Sai số lớn nhất", "max_error_pct")):
        lines.append(f"| {label} | " + " | ".join(f"{summary[k][key]}%" for k in keys) + " |")
    lines += ["", f"**MVP (≤ {MVP_LIMIT:.0f}%): {'ĐẠT' if v['mvp_pass'] else 'CHƯA ĐẠT'}** · "
                  f"**Nghiệm thu thực tế (≤ {ACCEPT_LIMIT:.0f}%): {'ĐẠT' if v['acceptance_pass'] else 'CHƯA ĐẠT'}**"]
    with open(path_base + ".md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Đo sai số đếm người so với đếm tay (NFR-02)")
    ap.add_argument("--truth", required=True, help="Tệp CSV số đếm tay")
    ap.add_argument("--presence", action="store_true", help="So số người trong khung hình thay vì lượt qua vạch")
    add_tracking_arguments(ap)
    ap.add_argument("--no-demographics", action="store_true",
                    help="Chọn mô hình đếm người như camera chạy --no-demographics (yolov8n.pt)")
    ap.add_argument("--buoc-khung", type=int, default=1,
                    help="Chỉ xử lý 1 trong N khung để chạy nhanh hơn (video 60 khung/giây: 3 = 20 khung/giây)")
    ap.add_argument("--out", default=None, help="Đường dẫn tệp kết quả (không có đuôi)")
    args = ap.parse_args(argv)

    args.model = model_for_camera(args.model, not args.no_demographics)
    model = None
    if args.presence:
        from ultralytics import YOLO

        model = YOLO(args.model)
    base = os.path.dirname(os.path.abspath(args.truth))
    out = os.path.abspath(args.out) if args.out else os.path.splitext(os.path.abspath(args.truth))[0] + "_ketqua"
    rows = []
    events = None if args.presence else []
    with open(args.truth, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            video = _resolve(r["video"].strip(), base)
            video_label = _relative_path(video, os.path.dirname(out))
            if args.presence:
                pred = count_presence(video, r["second"], model, args.conf, imgsz=args.imgsz, max_width=args.max_width)
                rows.append({"video": video_label, "second": r["second"], "true_count": int(r["true_count"]),
                             "pred_count": pred})
            else:
                line = r.get("line", "").strip()
                video_events = []
                p_in, p_out = count_crossings(video, _resolve(line, ROOT) if line else None, args.model, args.conf,
                                              imgsz=args.imgsz, max_width=args.max_width, tracker=args.tracker,
                                              events=video_events, step=args.buoc_khung)
                events.extend({**event, "video": video_label} for event in video_events)
                rows.append({"video": video_label, "true_in": int(r["true_in"]), "true_out": int(r["true_out"]),
                             "pred_in": p_in, "pred_out": p_out})
            print(f"  ✓ {os.path.basename(video)}: {rows[-1]}")
    if not rows:
        print("Tệp CSV không có dòng nào.")
        return 1
    mode = "presence" if args.presence else "crossing"
    summary = summarize(rows, ["count"] if args.presence else ["in", "out"])
    print("\n" + write_report(out, mode, rows, summary, args.model, tracking=args, events=events))
    print(f"\nĐã lưu {out}.md và {out}.csv")
    if events is not None:
        print(f"Đã lưu {out}_events.csv")
    return 0 if summary["verdict"]["mvp_pass"] else 2


if __name__ == "__main__":
    sys.exit(main())
