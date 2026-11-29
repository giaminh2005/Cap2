"""
tests/test_insight_face.py  —  Cat mat dung chuan genderage cua InsightFace (khong can tep mo hinh)
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ai_engine"))

import insight_face as F  # noqa: E402


def test_crop_is_1_5x_face_box_centered():
    img = np.zeros((400, 400, 3), np.uint8)
    img[150:250, 150:250] = 255                      # "mat" 100x100 o giua
    face = F.crop_for_genderage(img, [150, 150, 250, 250])
    assert face.shape == (96, 96, 3)
    ys, xs = np.where(face[:, :, 0] > 128)
    # khung mat chiem 1/1.5 = 64 px giua anh 96x96 (con lai la tran, cam, toc, nen)
    assert abs((xs.max() - xs.min() + 1) - 64) <= 2 and abs((ys.max() - ys.min() + 1) - 64) <= 2
    assert abs(xs.mean() - 47.5) < 1.5 and abs(ys.mean() - 47.5) < 1.5


def test_nms_keeps_best_of_overlapping_boxes():
    dets = np.array([[0, 0, 100, 100, 0.9], [5, 5, 105, 105, 0.8], [300, 300, 350, 350, 0.7]], np.float32)
    assert sorted(F._nms(dets, 0.4)) == [0, 2]


def test_head_box_from_keypoints():
    kp = [[200, 120], [190, 110], [210, 110], [180, 115], [220, 115]] + [[0, 0]] * 12
    conf = [0.9] * 5 + [0] * 12
    x0, y0, x1, y1 = F.head_box_from_keypoints(kp, conf, (480, 640, 3))
    assert x0 < 180 and x1 > 220 and y0 < 110 and y1 > 120
    assert F.head_box_from_keypoints(kp, [0.1] * 17, (480, 640, 3)) is None


def test_input_size_does_not_upscale_small_crops():
    assert F._input_size_for(np.zeros((200, 200, 3))) == (224, 224)
    assert F._input_size_for(np.zeros((720, 1280, 3))) == (640, 384)
