"""
tools/ke_vach_video.py  —  Ke vach dem cho VIDEO DO (eval_counting.py), khong can chay camera/may chu
======================================================================================================
Ke vach:
    python tools/ke_vach_video.py video/worker-zone-detection.mp4 --out sample_data/line_worker.json
    (--at 5 : lay khung hinh o giay thu 5 de ke; mac dinh giay 0)
  - Click diem dau, diem cuoi cua vach (vi du doc theo bang vang den tren san).
  - Click 1 diem o PHIA CAU (phia di vao). Di tu phia kia sang phia nay = "vao" (in).
  - Phim S hoac Enter: luu · R: ke lai · Q / Esc: thoat khong luu.
Xem lai (kiem tra vach tren ca video, chua dem):
    python tools/ke_vach_video.py video/worker-zone-detection.mp4 --check sample_data/line_worker.json
Tep JSON dung chung dinh dang voi ai_engine/config/line_cam*.json (LineCrossingCounter.save/load).
"""
import argparse
import os
import sys

import cv2

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "ai_engine"))
from line_crossing import LineCrossingCounter  # noqa: E402

MAX_W = 1280
WIN = "Ke vach video - S luu, R ke lai, Q thoat"


def _fit(frame):
    h, w = frame.shape[:2]
    s = min(1.0, MAX_W / w)
    return cv2.resize(frame, (int(w * s), int(h * s))) if s < 1 else frame.copy()


def _draw(img, line_pts, side):
    h, w = img.shape[:2]
    for p in line_pts:
        cv2.circle(img, (int(p[0] * w), int(p[1] * h)), 6, (0, 255, 255), -1)
    if len(line_pts) == 2:
        a = (int(line_pts[0][0] * w), int(line_pts[0][1] * h))
        b = (int(line_pts[1][0] * w), int(line_pts[1][1] * h))
        cv2.line(img, a, b, (0, 0, 255), 3)
        if side:
            mid = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
            sp = (int(side[0] * w), int(side[1] * h))
            cv2.arrowedLine(img, mid, sp, (0, 200, 0), 3, tipLength=0.15)
            cv2.putText(img, "VAO (in)", (sp[0] + 8, sp[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 0), 2)
    msg = ["Click diem dau cua vach", "Click diem cuoi cua vach", "Click 1 diem o PHIA VAO", "S/Enter: luu  R: ke lai  Q: thoat"][min(len(line_pts) + (1 if side else 0), 3)]
    cv2.rectangle(img, (0, 0), (w, 34), (0, 0, 0), -1)
    cv2.putText(img, msg, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    return img


def draw_mode(video, out, at):
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        sys.exit(f"Khong mo duoc video: {video}")
    cap.set(cv2.CAP_PROP_POS_MSEC, at * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        sys.exit("Khong doc duoc khung hinh (thu --at nho hon).")
    base = _fit(frame)
    st = {"pts": [], "side": None}

    def on_mouse(ev, x, y, *_):
        if ev != cv2.EVENT_LBUTTONDOWN:
            return
        p = (x / base.shape[1], y / base.shape[0])
        if len(st["pts"]) < 2:
            st["pts"].append(p)
        elif st["side"] is None:
            st["side"] = p

    cv2.namedWindow(WIN)
    cv2.setMouseCallback(WIN, on_mouse)
    while True:
        cv2.imshow(WIN, _draw(base.copy(), st["pts"], st["side"]))
        k = cv2.waitKey(30) & 0xFF
        if k in (ord("q"), 27):
            print("Thoat, khong luu.")
            break
        if k in (ord("r"), ord("R")):
            st = {"pts": [], "side": None}
        if k in (ord("s"), ord("S"), 13) and len(st["pts"]) == 2 and st["side"]:
            try:
                line = LineCrossingCounter(p1=st["pts"][0], p2=st["pts"][1], bridge_point=st["side"])
            except ValueError as e:
                print(f"Diem phia vao nam tren vach, ke lai: {e}")
                st["side"] = None
                continue
            line.save(out)
            print(f"Da luu {out}: {line.to_dict()}")
            break
    cv2.destroyAllWindows()


def check_mode(video, line_file):
    line = LineCrossingCounter.load(line_file)
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        img = _draw(_fit(frame), [line.p1, line.p2], line.bridge_point)
        cv2.imshow("Kiem tra vach - Q thoat, phim cach tam dung", img)
        k = cv2.waitKey(int(1000 / fps)) & 0xFF
        if k in (ord("q"), 27):
            break
        if k == ord(" "):
            cv2.waitKey(0)
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Ke va kiem tra vach dem cho video do")
    ap.add_argument("video")
    ap.add_argument("--out", help="Tep JSON se luu vach")
    ap.add_argument("--at", type=float, default=0.0, help="Giay lay khung hinh de ke")
    ap.add_argument("--check", help="Tep JSON vach can xem lai tren video")
    a = ap.parse_args()
    if a.check:
        check_mode(a.video, a.check)
    elif a.out:
        draw_mode(a.video, a.out, a.at)
    else:
        ap.error("Can --out (ke vach) hoac --check (xem lai)")
