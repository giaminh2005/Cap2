"""Cấu hình và xử lý YOLO dùng chung cho camera và phép đo trên video."""

import os

DEFAULT_CONF = 0.35
DEFAULT_IMGSZ = 640
DEFAULT_MAX_WIDTH = 1280
DEFAULT_TRACKER = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "trackers", "smartcau_botsort.yaml")
REID_TRACKER = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "trackers", "smartcau_botsort_reid.yaml")


def add_tracking_arguments(parser):
    parser.add_argument("--model", help="Tệp mô hình YOLO")
    parser.add_argument("--conf", type=float, default=DEFAULT_CONF,
                        help="Ngưỡng tin cậy phát hiện người (mặc định 0.35)")
    parser.add_argument("--imgsz", type=int, default=DEFAULT_IMGSZ,
                        help="Kích thước ảnh đưa vào YOLO (mặc định 640)")
    parser.add_argument("--max-width", type=int, default=DEFAULT_MAX_WIDTH,
                        help="Chiều rộng khung tối đa trước xử lý (mặc định 1280, 0 = giữ nguyên)")
    parser.add_argument("--tracker", default=DEFAULT_TRACKER,
                        help="Tệp cấu hình theo dõi (mặc định smartcau_botsort.yaml)")
    parser.add_argument("--reid", dest="tracker", action="store_const", const=REID_TRACKER,
                        help="Bật ReID (đặc trưng ngoại hình) để giữ ID khi đông người; chậm hơn. "
                             "Đo bằng tools/eval_counting.py trước khi dùng thật")


def model_for_camera(model, demographics):
    if model is not None:
        return model
    return "yolov8n-pose.pt" if demographics else "yolov8n.pt"


def prepare_frame(frame, max_width):
    if max_width and frame.shape[1] > max_width:
        import cv2

        scale = max_width / frame.shape[1]
        return cv2.resize(frame, (max_width, int(frame.shape[0] * scale)), interpolation=cv2.INTER_AREA)
    return frame


def track_people(model, frame, *, conf, imgsz, tracker):
    return model.track(frame, persist=True, classes=[0], conf=conf, imgsz=imgsz, tracker=tracker, verbose=False)[0]


def tracked_boxes(results):
    boxes = results.boxes
    if boxes is None or boxes.id is None:
        return
    for box, tid in zip(boxes, boxes.id):
        x1, y1, x2, y2 = box.xyxy[0].tolist()
        yield int(tid), (int(x1), int(y1), int(x2 - x1), int(y2 - y1))
