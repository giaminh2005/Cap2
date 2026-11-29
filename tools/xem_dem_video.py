"""
tools/xem_dem_video.py  —  XEM TRUC TIEP qua trinh dem tren video do (cung thuat toan voi eval_counting.py)
==========================================================================================================
    python tools/xem_dem_video.py video/worker-zone-detection.mp4 --line sample_data/line_worker.json
    (bo --line = vach mac dinh ngang giua hinh) · --model yolov8s.pt · --conf 0.4
Hien: khung nguoi + ID, diem chan, vach do, mui ten phia VAO, so VAO/RA cong don.
Phim: cach = tam dung/chay tiep · Q / Esc = thoat. Cuoi video in tong so VAO/RA.
Cong cu chi de XEM; so lieu nghiem thu van lay tu eval_counting.py.
"""
import argparse
import os
import sys

import cv2

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "ai_engine"))
from line_crossing import LineCrossingCounter, foot_point  # noqa: E402

MAX_W = 1280


def main():
    ap = argparse.ArgumentParser(description="Xem truc tiep dem nguoi qua vach tren video")
    ap.add_argument("video")
    ap.add_argument("--line", help="Tep JSON vach (tu ke_vach_video.py)")
    ap.add_argument("--model", default="yolov8n.pt")
    ap.add_argument("--conf", type=float, default=0.4)
    a = ap.parse_args()

    from ultralytics import YOLO
    model = YOLO(a.model)
    line = LineCrossingCounter.load(a.line) if a.line else LineCrossingCounter()
    cap = cv2.VideoCapture(a.video)
    if not cap.isOpened():
        sys.exit(f"Khong mo duoc video: {a.video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 15
    n_in = n_out = frame_i = 0
    flash = {}   # tid -> (chu, so khung con hien)
    paused = False
    win = "Xem dem nguoi - cach: tam dung, Q: thoat"
    while True:
        if not paused:
            ok, frame = cap.read()
            if not ok:
                break
            t = frame_i / fps
            frame_i += 1
            h, w = frame.shape[:2]
            res = model.track(frame, persist=True, classes=[0], conf=a.conf, verbose=False)[0]
            img = frame.copy()
            if res.boxes is not None and res.boxes.id is not None:
                for box, tid in zip(res.boxes, res.boxes.id):
                    tid = int(tid)
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    fp = foot_point((x1, y1, x2 - x1, y2 - y1), w, h)
                    ev = line.update(tid, fp, t)
                    if ev == "in":
                        n_in += 1; flash[tid] = ("VAO", int(fps))
                    elif ev == "out":
                        n_out += 1; flash[tid] = ("RA", int(fps))
                    color = (0, 200, 0) if line.signed_distance(fp) > 0 else (255, 160, 0)
                    cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
                    cv2.circle(img, (int(fp[0] * w), int(fp[1] * h)), 7, (0, 255, 255), -1)
                    cv2.putText(img, f"ID {tid}", (int(x1), max(20, int(y1) - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
                    if tid in flash:
                        txt, left = flash[tid]
                        cv2.putText(img, txt, (int(x1), int(y2) - 10), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 255), 4)
                        flash[tid] = (txt, left - 1) if left > 1 else None
                        if flash[tid] is None:
                            del flash[tid]
            a_ = (int(line.p1[0] * w), int(line.p1[1] * h)); b_ = (int(line.p2[0] * w), int(line.p2[1] * h))
            cv2.line(img, a_, b_, (0, 0, 255), 3)
            mid = ((a_[0] + b_[0]) // 2, (a_[1] + b_[1]) // 2)
            bp = (int(line.bridge_point[0] * w), int(line.bridge_point[1] * h))
            cv2.arrowedLine(img, mid, bp, (0, 200, 0), 3, tipLength=0.15)
            cv2.rectangle(img, (0, 0), (w, 48), (0, 0, 0), -1)
            cv2.putText(img, f"VAO: {n_in}   RA: {n_out}   giay {t:5.1f}", (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
            s = min(1.0, MAX_W / w)
            show = cv2.resize(img, (int(w * s), int(h * s))) if s < 1 else img
        cv2.imshow(win, show)
        k = cv2.waitKey(1 if not paused else 50) & 0xFF
        if k in (ord("q"), 27):
            break
        if k == ord(" "):
            paused = not paused
    cap.release()
    cv2.destroyAllWindows()
    print(f"Tong: VAO = {n_in}, RA = {n_out} ({os.path.basename(a.video)}, mo hinh {a.model})")


if __name__ == "__main__":
    main()
