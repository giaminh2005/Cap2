"""
tools/xem_dem_video.py  —  XEM TRUC TIEP qua trinh dem tren video do (cung thuat toan voi eval_counting.py)
==========================================================================================================
    python tools/xem_dem_video.py video/worker-zone-detection.mp4 --line sample_data/line_worker.json
    (bo --line = vach mac dinh ngang giua hinh)
Mac dinh dung CUNG mo hinh, --conf, --imgsz, --max-width, --tracker voi eval_counting.py, nen so VAO/RA
cuoi video khop voi bang ket qua do. Tham so giong lenh camera (--model, --reid, --no-demographics ...).
Chay nhanh hon (khong doi so dem): --hien-moi 3 (chi ve len man hinh 1/3 so khung, AI van xu ly moi khung)
                                   --khong-hien (khong mo cua so, chi in tung luot VAO/RA va tong).
Hien: khung nguoi + ID, diem chan, vach do, mui ten phia VAO, so VAO/RA cong don.
Phim: cach = tam dung/chay tiep · Q / Esc = thoat. Cuoi video in tong so VAO/RA va toc do xu ly.
Cong cu chi de XEM; so lieu nghiem thu van lay tu eval_counting.py.
"""
import argparse
import os
import sys
import time

import cv2

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "ai_engine"))
from line_crossing import LineCrossingCounter, foot_point  # noqa: E402
from person_tracking import (add_tracking_arguments, model_for_camera, prepare_frame,  # noqa: E402
                             track_people, tracked_boxes)

MAX_W = 1280


def main():
    ap = argparse.ArgumentParser(description="Xem truc tiep dem nguoi qua vach tren video")
    ap.add_argument("video")
    ap.add_argument("--line", help="Tep JSON vach (tu ke_vach_video.py)")
    add_tracking_arguments(ap)
    ap.add_argument("--no-demographics", action="store_true",
                    help="Dung mo hinh dem nguoi nhu camera chay --no-demographics (yolov8n.pt)")
    ap.add_argument("--hien-moi", type=int, default=1,
                    help="Chi ve len man hinh 1 trong N khung (AI van xu ly moi khung, so dem khong doi)")
    ap.add_argument("--buoc-khung", type=int, default=1,
                    help="AI chi xu ly 1 trong N khung (video 60 khung/giay: 3 = 20 khung/giay nhu camera that)")
    ap.add_argument("--khong-hien", action="store_true", help="Khong mo cua so, chi in ket qua")
    a = ap.parse_args()
    a.model = model_for_camera(a.model, not a.no_demographics)
    every = max(1, a.hien_moi)

    from ultralytics import YOLO
    model = YOLO(a.model)
    line = LineCrossingCounter.load(a.line) if a.line else LineCrossingCounter()
    cap = cv2.VideoCapture(a.video)
    if not cap.isOpened():
        sys.exit(f"Khong mo duoc video: {a.video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 15
    n_in = n_out = frame_i = n_done = 0
    flash = {}   # tid -> (chu, so khung con hien)
    paused = False
    show = None
    t_start = time.perf_counter()
    win = "Xem dem nguoi - cach: tam dung, Q: thoat"
    while True:
        if not paused:
            for _ in range(max(1, a.buoc_khung) - 1):   # bo qua khung (grab khong giai ma anh, rat nhanh)
                if cap.grab():
                    frame_i += 1
            ok, frame = cap.read()
            if not ok:
                break
            t = frame_i / fps
            frame_i += 1
            n_done += 1
            frame = prepare_frame(frame, a.max_width)
            h, w = frame.shape[:2]
            res = track_people(model, frame, conf=a.conf, imgsz=a.imgsz, tracker=a.tracker)
            draw = not a.khong_hien and (n_done - 1) % every == 0
            img = frame if draw else None
            for tid, (x1, y1, bw, bh) in tracked_boxes(res):
                x2, y2 = x1 + bw, y1 + bh
                fp = foot_point((x1, y1, bw, bh), w, h)
                ev = line.update(tid, fp, t)
                if ev:
                    print(f"giay {t:6.1f}  ID {tid:<4} {'VAO' if ev == 'in' else 'RA'}")
                if ev == "in":
                    n_in += 1; flash[tid] = ("VAO", int(fps))
                elif ev == "out":
                    n_out += 1; flash[tid] = ("RA", int(fps))
                if draw:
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
            if not draw:
                continue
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
    if not a.khong_hien:
        cv2.destroyAllWindows()
    secs = time.perf_counter() - t_start
    print(f"Tong: VAO = {n_in}, RA = {n_out} ({os.path.basename(a.video)}, mo hinh {a.model})")
    print(f"AI xu ly {n_done}/{frame_i} khung trong {secs:.0f} giay = {n_done / max(secs, 1e-6):.1f} khung/giay; "
          f"video dai {frame_i / fps:.0f} giay, {fps:.0f} khung/giay")


if __name__ == "__main__":
    main()
