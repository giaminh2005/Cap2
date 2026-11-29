"""
insight_face.py  —  Tim mat + doan gioi tinh / tuoi bang bo mo hinh InsightFace buffalo_s, DUNG CHUAN cua no
==========================================================================================================
Chi can onnxruntime + opencv + numpy (KHONG can "pip install insightface", von kho cai tren Windows).

Vi sao co tep nay (do chinh xac do duoc truoc day rat thap: gioi tinh 66-74%, nhom tuoi dung 14-21%):
  Mo hinh genderage.onnx duoc huan luyen tren anh mat cat theo DUNG 1 cach: lay khung mat cua bo tim
  mat SCRFD (det_500m.onnx, cung bo buffalo_s), phong to 1.5 lan quanh tam khung, dua ve 96x96, KHONG
  xoay, KHONG chinh sang. Ban cu lai dua vao khung mat SAT cua DeepFace (khong co tran/cam/toc, ty le
  khac han) + da qua CLAHE -> anh lech xa du lieu huan luyen -> doan gan nhu ngau nhien.
  Tep nay lam lai dung y het cach cua thu vien insightface (FaceAnalysis): SCRFD tim mat -> cat 1.5x
  -> genderage.

Mo hinh: dat 2 tep det_500m.onnx va genderage.onnx (trong buffalo_s.zip) vao
    ai_engine/models/buffalo_s/   hoac   ~/.insightface/models/buffalo_s/
Neu thieu va may co Internet, ham load() tu tai buffalo_s.zip (~120 MB) tu GitHub cua insightface.
LUU Y GIAY PHEP: mo hinh InsightFace chi cho phep dung nghien cuu / phi thuong mai (do an mon hoc: duoc).
"""

import os
import threading
import zipfile
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIRS = [os.path.join(_HERE, "models", "buffalo_s"),
              os.path.expanduser(os.path.join("~", ".insightface", "models", "buffalo_s"))]
BUFFALO_S_URL = "https://github.com/deepinsight/insightface/releases/download/model-zoo/buffalo_s.zip"
DET_FILE, GA_FILE = "det_500m.onnx", "genderage.onnx"

DET_THRESH = 0.5
NMS_THRESH = 0.4
GA_SIZE = 96
GA_CONTEXT = 1.5          # genderage nhin vung 1.5 x khung mat (dung nhu insightface)

_lock = threading.Lock()
_det = None
_ga = None
_error: Optional[Exception] = None


def _find(name: str) -> Optional[str]:
    for d in MODEL_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None


def _download():
    """Tai buffalo_s.zip ve ~/.insightface/models/buffalo_s (chi khi thieu mo hinh)."""
    import urllib.request
    dst = MODEL_DIRS[1]
    os.makedirs(dst, exist_ok=True)
    zpath = dst + ".zip"
    print(f"[InsightFace] Đang tải mô hình buffalo_s (~120 MB) về {dst} ... (chỉ lần đầu)")
    urllib.request.urlretrieve(BUFFALO_S_URL, zpath)
    with zipfile.ZipFile(zpath) as z:
        for m in z.namelist():
            base = os.path.basename(m)
            if base.endswith(".onnx"):
                with z.open(m) as src, open(os.path.join(dst, base), "wb") as out:
                    out.write(src.read())
    os.remove(zpath)


def load() -> bool:
    """Nap 2 mo hinh 1 lan. True neu san sang. Loi chi in 1 lan."""
    global _det, _ga, _error
    if _det is not None and _ga is not None:
        return True
    if _error is not None:
        return False
    with _lock:
        if _det is not None and _ga is not None:
            return True
        try:
            import onnxruntime as ort
            if _find(DET_FILE) is None or _find(GA_FILE) is None:
                _download()
            opts = ort.SessionOptions()
            opts.log_severity_level = 3
            prov = ["CPUExecutionProvider"]
            _det = _SCRFD(ort.InferenceSession(_find(DET_FILE), opts, providers=prov))
            _ga = ort.InferenceSession(_find(GA_FILE), opts, providers=prov)
            return True
        except Exception as e:  # thieu onnxruntime, khong tai duoc mo hinh...
            _error = e
            print(f"[CẢNH BÁO] Không nạp được InsightFace buffalo_s ({type(e).__name__}: {e}). "
                  f"Đặt {DET_FILE} và {GA_FILE} vào {MODEL_DIRS[0]} rồi chạy lại.")
            return False


def last_error() -> Optional[Exception]:
    return _error


# ------------------------------------------------------------------ SCRFD (tim mat)
class _SCRFD:
    """Giai ma dau ra SCRFD giong insightface.model_zoo.scrfd (3 tang stride 8/16/32, 2 anchor/o)."""

    def __init__(self, session):
        self.s = session
        self.input_name = session.get_inputs()[0].name
        self.output_names = [o.name for o in session.get_outputs()]
        n = len(self.output_names)
        self.fmc = 3 if n in (6, 9) else 5
        self.strides = [8, 16, 32] if self.fmc == 3 else [8, 16, 32, 64, 128]
        self.num_anchors = 2 if self.fmc == 3 else 1
        self.use_kps = n in (9, 15)
        self.batched = len(session.get_outputs()[0].shape) == 3
        self._centers = {}

    def _anchor_centers(self, h, w, stride):
        key = (h, w, stride)
        c = self._centers.get(key)
        if c is None:
            c = np.stack(np.mgrid[:h, :w][::-1], axis=-1).astype(np.float32)
            c = (c * stride).reshape((-1, 2))
            if self.num_anchors > 1:
                c = np.stack([c] * self.num_anchors, axis=1).reshape((-1, 2))
            self._centers[key] = c
        return c

    def detect(self, img, input_size: Tuple[int, int], thresh: float = DET_THRESH):
        """img BGR. input_size (w, h), boi so cua 32. Tra ve (dets Nx5 [x1,y1,x2,y2,score], kps Nx5x2)."""
        iw, ih = input_size
        ratio = img.shape[0] / img.shape[1]
        if ratio > ih / iw:
            nh, nw = ih, int(ih / ratio)
        else:
            nw, nh = iw, int(iw * ratio)
        scale = nh / img.shape[0]
        canvas = np.zeros((ih, iw, 3), np.uint8)
        canvas[:nh, :nw] = cv2.resize(img, (max(1, nw), max(1, nh)))
        blob = cv2.dnn.blobFromImage(canvas, 1.0 / 128, (iw, ih), (127.5, 127.5, 127.5), swapRB=True)
        outs = self.s.run(self.output_names, {self.input_name: blob})
        scores_l, boxes_l, kps_l = [], [], []
        for i, st in enumerate(self.strides):
            sc = outs[i][0] if self.batched else outs[i]
            bb = (outs[i + self.fmc][0] if self.batched else outs[i + self.fmc]) * st
            centers = self._anchor_centers(ih // st, iw // st, st)
            pos = np.where(sc[:, 0] >= thresh)[0] if sc.ndim == 2 else np.where(sc >= thresh)[0]
            if pos.size == 0:
                continue
            c = centers[pos]
            b = bb[pos]
            boxes_l.append(np.stack([c[:, 0] - b[:, 0], c[:, 1] - b[:, 1], c[:, 0] + b[:, 2], c[:, 1] + b[:, 3]], -1))
            scores_l.append(sc[pos].reshape(-1))
            if self.use_kps:
                kp = (outs[i + 2 * self.fmc][0] if self.batched else outs[i + 2 * self.fmc]) * st
                kp = kp[pos].reshape(-1, 5, 2) + c[:, None, :]
                kps_l.append(kp)
        if not scores_l:
            return np.zeros((0, 5), np.float32), np.zeros((0, 5, 2), np.float32)
        scores = np.concatenate(scores_l)
        boxes = np.concatenate(boxes_l) / scale
        kps = np.concatenate(kps_l) / scale if kps_l else np.zeros((len(scores), 5, 2), np.float32)
        order = scores.argsort()[::-1]
        dets = np.hstack([boxes, scores[:, None]]).astype(np.float32)[order]
        kps = kps[order]
        keep = _nms(dets, NMS_THRESH)
        return dets[keep], kps[keep]


def _nms(dets, thresh):
    x1, y1, x2, y2, s = dets.T
    areas = (x2 - x1 + 1) * (y2 - y1 + 1)
    order = s.argsort()[::-1]
    keep = []
    while order.size > 0:
        i = order[0]
        keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        inter = np.maximum(0.0, xx2 - xx1 + 1) * np.maximum(0.0, yy2 - yy1 + 1)
        ovr = inter / (areas[i] + areas[order[1:]] - inter)
        order = order[np.where(ovr <= thresh)[0] + 1]
    return keep


def _input_size_for(img, max_side: int = 640) -> Tuple[int, int]:
    """Kich thuoc dau vao SCRFD: theo anh (boi so 32), khong lon hon max_side. Anh nho (mat da cat san)
    KHONG bi phong to len 640 -> mat khong qua to so voi anchor cua SCRFD."""
    h, w = img.shape[:2]
    s = min(1.0, max_side / max(h, w))
    return (max(64, int(np.ceil(w * s / 32)) * 32), max(64, int(np.ceil(h * s / 32)) * 32))


def detect_faces(img, max_side: int = 640, thresh: float = DET_THRESH, pad_retry: bool = True):
    """Tim mat trong anh BGR. Tra ve (dets, kps) theo toa do anh goc.
    pad_retry: anh mat da cat sat (UTKFace, FairFace, vung dau nho) thuong KHONG tim duoc vi mat chiem
    het anh -> them vien den 40% moi phia roi tim lai."""
    if not load() or img is None or img.size == 0:
        return np.zeros((0, 5), np.float32), np.zeros((0, 5, 2), np.float32)
    dets, kps = _det.detect(img, _input_size_for(img, max_side), thresh)
    if len(dets) == 0 and pad_retry:
        h, w = img.shape[:2]
        p = int(0.4 * max(h, w))
        padded = cv2.copyMakeBorder(img, p, p, p, p, cv2.BORDER_CONSTANT, value=(0, 0, 0))
        dets, kps = _det.detect(padded, _input_size_for(padded, max_side), thresh)
        if len(dets):
            dets = dets.copy()
            dets[:, :4] -= p
            kps = kps - p
    return dets, kps


# ------------------------------------------------------------------ gioi tinh / tuoi
def crop_for_genderage(img, bbox):
    """Cat dung chuan insightface: tam khung mat, canh = 1.5 x max(rong, cao), dua ve 96x96, vien den."""
    x1, y1, x2, y2 = [float(v) for v in bbox[:4]]
    w, h = x2 - x1, y2 - y1
    s = GA_SIZE / (max(w, h) * GA_CONTEXT)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    M = np.array([[s, 0, GA_SIZE / 2 - cx * s], [0, s, GA_SIZE / 2 - cy * s]], np.float32)
    return cv2.warpAffine(img, M, (GA_SIZE, GA_SIZE), borderValue=0.0)


def predict_genderage(face96) -> Optional[Tuple[str, float, float]]:
    """face96: anh 96x96 BGR (tu crop_for_genderage). Tra ve (gender 'Man'/'Woman', p_man 0..1, age)."""
    if not load():
        return None
    blob = cv2.dnn.blobFromImage(face96, 1.0, (GA_SIZE, GA_SIZE), (0, 0, 0), swapRB=True)
    pred = _ga.run(None, {_ga.get_inputs()[0].name: blob})[0][0]
    logits = pred[:2].astype(np.float64)
    e = np.exp(logits - logits.max())
    p_man = float(e[1] / e.sum())
    return ("Man" if p_man >= 0.5 else "Woman"), p_man, float(pred[2]) * 100.0


def genderage(img, bbox, flip_tta: bool = True) -> Optional[Dict]:
    """Doan gioi tinh / tuoi cho 1 khung mat (toa do trong img). flip_tta: trung binh them anh lat guong
    (on dinh hon, ton them ~2 ms)."""
    face = crop_for_genderage(img, bbox)
    r = predict_genderage(face)
    if r is None:
        return None
    _, p_man, age = r
    if flip_tta:
        r2 = predict_genderage(cv2.flip(face, 1))
        if r2 is not None:
            p_man, age = (p_man + r2[1]) / 2, (age + r2[2]) / 2
    g = "Man" if p_man >= 0.5 else "Woman"
    return {"gender": g, "gender_confidence": round(100.0 * max(p_man, 1 - p_man), 1),
            "age": int(round(age)), "p_man": p_man}


def analyze(img, max_side: int = 640, flip_tta: bool = True) -> List[Dict]:
    """Tim tat ca mat + gioi tinh / tuoi. Moi phan tu: {bbox, det_score, kps, region{x,y,w,h}, gender,
    gender_confidence, age, p_man}. Sap xep theo dien tich mat giam dan."""
    dets, kps = detect_faces(img, max_side=max_side)
    out = []
    for d, k in zip(dets, kps):
        ga = genderage(img, d, flip_tta=flip_tta)
        if ga is None:
            continue
        x1, y1, x2, y2 = d[:4]
        out.append({**ga, "bbox": d[:4].tolist(), "det_score": float(d[4]), "kps": k.tolist(),
                    "region": {"x": int(round(x1)), "y": int(round(y1)),
                               "w": int(round(x2 - x1)), "h": int(round(y2 - y1))}})
    out.sort(key=lambda f: f["region"]["w"] * f["region"]["h"], reverse=True)
    return out


def head_box_from_keypoints(keypoints, kp_conf, frame_shape, min_conf: float = 0.3):
    """Vung dau (x0, y0, x1, y1) tu keypoint YOLO-pose (mui, 2 mat, 2 tai) - de tim mat trong 1 vung nho
    o DO PHAN GIAI GOC thay vi ca khung hinh. None neu khong du keypoint."""
    if keypoints is None or kp_conf is None or len(keypoints) < 5:
        return None
    pts = [keypoints[i] for i in range(5) if kp_conf[i] >= min_conf]
    if len(pts) < 2:
        return None
    pts = np.asarray(pts, np.float32)
    cx, cy = pts[:, 0].mean(), pts[:, 1].mean()
    span = max(pts[:, 0].max() - pts[:, 0].min(), pts[:, 1].max() - pts[:, 1].min(), 8.0)
    half = span * 2.2
    fh, fw = frame_shape[:2]
    x0, y0 = int(max(0, cx - half)), int(max(0, cy - half * 1.1))
    x1, y1 = int(min(fw, cx + half)), int(min(fh, cy + half * 1.1))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    return x0, y0, x1, y1


def analyze_head(frame, keypoints, kp_conf, flip_tta: bool = True) -> Optional[Dict]:
    """Camera that: cat vung dau theo keypoint, tim mat SCRFD trong vung do (phong to vung nho de mat
    xa van tim duoc), doan gioi tinh / tuoi tren khung hinh GOC. Tra ve ket qua mat gan tam vung dau nhat
    (kem 'eye_px' = khoang cach 2 mat, de danh gia chat luong) hoac None."""
    hb = head_box_from_keypoints(keypoints, kp_conf, frame.shape)
    if hb is None or not load():
        return None
    x0, y0, x1, y1 = hb
    roi = frame[y0:y1, x0:x1]
    # Mat xa (vung dau < 160 px) -> phong to len ~160 px de SCRFD tim duoc (stride 8 can mat >= ~10 px)
    up = max(1.0, 160.0 / max(roi.shape[:2]))
    roi_in = cv2.resize(roi, None, fx=up, fy=up, interpolation=cv2.INTER_CUBIC) if up > 1 else roi
    dets, kps = detect_faces(roi_in, max_side=320, pad_retry=True)
    if len(dets) == 0:
        return None
    ccx, ccy = roi_in.shape[1] / 2, roi_in.shape[0] / 2
    i = int(np.argmin([((d[0] + d[2]) / 2 - ccx) ** 2 + ((d[1] + d[3]) / 2 - ccy) ** 2 for d in dets]))
    d = dets[i].copy()
    k = kps[i] / up + np.array([x0, y0], np.float32)
    d[:4] = d[:4] / up + np.array([x0, y0, x0, y0], np.float32)
    ga = genderage(frame, d, flip_tta=flip_tta)
    if ga is None:
        return None
    eye_px = float(np.hypot(*(k[1] - k[0])))
    return {**ga, "bbox": d[:4].tolist(), "det_score": float(d[4]), "kps": k.tolist(), "eye_px": eye_px}
