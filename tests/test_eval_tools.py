"""
tests/test_eval_tools.py  —  Kiem thu phan TINH TOAN cua 2 script nghiem thu (khong can YOLO / DeepFace)
"""

import csv
import os
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))

import eval_counting as ec  # noqa: E402
import eval_demographics as ed  # noqa: E402


def test_error_pct_and_verdict():
    assert ec.error_pct(9, 10) == 10.0 and ec.error_pct(0, 0) == 0.0 and ec.error_pct(3, 0) == 100.0
    rows = [{"video": "a", "true_in": 20, "pred_in": 18, "true_out": 10, "pred_out": 10},
            {"video": "b", "true_in": 50, "pred_in": 56, "true_out": 40, "pred_out": 37},
            {"video": "c", "true_in": 10, "pred_in": 12, "true_out": 10, "pred_out": 11}]
    s = ec.summarize(rows, ["in", "out"])
    assert s["in"]["total_error_pct"] == round(abs(86 - 80) / 80 * 100, 1)
    assert s["in"]["mean_error_pct"] == round((10 + 12 + 20) / 3, 1)
    assert s["verdict"]["mvp_pass"] and not s["verdict"]["acceptance_pass"] and s["verdict"]["n_videos"] == 3


@pytest.mark.parametrize("options,model_name,width,imgsz,conf,tracker_name", [
    ([], "yolov8n-pose.pt", 1280, 640, 0.35, "smartcau_botsort.yaml"),
    (["--no-demographics", "--max-width", "1920", "--imgsz", "608", "--conf", "0.5",
      "--tracker", "bytetrack.yaml"], "yolov8n.pt", 1920, 608, 0.5, "bytetrack.yaml"),
])
def test_eval_crossings_uses_camera_settings_and_exports_events(tmp_path, monkeypatch, options, model_name,
                                                               width, imgsz, conf, tracker_name):
    class Boxes(list):
        id = [42]

    def result(bottom):
        box = SimpleNamespace(xyxy=np.array([[0, 0, 20, bottom]]))
        return [SimpleNamespace(boxes=Boxes([box]))]

    frame = np.zeros((90, 1920, 3), dtype=np.uint8)
    capture = Mock()
    capture.isOpened.return_value = True
    capture.get.return_value = 20.0
    capture.read.side_effect = [(True, frame)] * 8 + [(False, None)]
    monkeypatch.setattr(cv2, "VideoCapture", Mock(return_value=capture))
    model = Mock()
    model.track.side_effect = [result(20)] + [result(50)] * 7   # o phia cau >= 0,3 giay moi tinh
    create_model = Mock(return_value=model)
    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=create_model))
    truth = tmp_path / "truth.csv"
    truth.write_text("video,true_in,true_out,line\nclip.mp4,1,0,\n", encoding="utf-8")

    assert ec.main(["--truth", str(truth), *options]) == 0
    create_model.assert_called_once_with(model_name)
    assert model.track.call_count == 8
    for call in model.track.call_args_list:
        assert call.args[0].shape[1] == width
        assert call.kwargs["classes"] == [0] and call.kwargs["persist"] is True
        assert call.kwargs["conf"] == conf and call.kwargs["imgsz"] == imgsz
        assert os.path.basename(call.kwargs["tracker"]) == tracker_name
    capture.release.assert_called_once()
    with (tmp_path / "truth_ketqua_events.csv").open(encoding="utf-8-sig", newline="") as fp:
        assert list(csv.DictReader(fp)) == [
            {"video": "clip.mp4", "frame": "7", "second": "0.350", "direction": "in", "track_id": "42"},
        ]
    report = (tmp_path / "truth_ketqua.md").read_text(encoding="utf-8")
    assert tracker_name in report and "truth_ketqua_events.csv" in report


def test_age_bucket():
    assert ed.age_bucket(25, ed.PROJECT_EDGES) == ed.PROJECT_AGE.index("25-34")
    assert ed.age_bucket(2, ed.FAIRFACE_EDGES) == 0 and ed.age_bucket(85, ed.FAIRFACE_EDGES) == 8
    assert ed.age_bucket(None, ed.PROJECT_EDGES) == -1


def _rec(group, tg, pg, ta=4, pa=4):
    return {"group": group, "true_gender": tg, "pred_gender": pg, "true_age": ta, "pred_age": pa,
            "true_origin": "Trong nuoc", "pred_origin": "Trong nuoc"}


def test_evaluate_metrics_and_fairness():
    recs = ([_rec("East Asian", "Man", "Man")] * 45 + [_rec("East Asian", "Man", "Woman")] * 5      # 90%
            + [_rec("White", "Woman", "Woman")] * 40 + [_rec("White", "Woman", "Man")] * 10         # 80%
            + [_rec("Black", "Man", None, pa=-1)] * 10)                                              # khong thay mat
    r = ed.evaluate(recs)
    o, v = r["overall"], r["verdict"]
    assert o["n_images"] == 110 and o["n_found"] == 100 and o["coverage_pct"] == 90.9
    assert o["gender_acc"] == 85.0 and v["gender_pass"]
    assert r["by_group"]["East Asian"]["gender_acc"] == 90.0 and r["by_group"]["White"]["gender_acc"] == 80.0
    assert v["fairness_gap_pct"] == 10.0 and not v["fairness_pass"]
    assert o["age_exact_acc"] == 100.0 and v["age_within1_pass"]


def test_utkface_loader(tmp_path):
    for fn in ("25_1_2_20170116.jpg", "8_0_0_2017.jpg", "bad.jpg", "30_9_1_x.jpg"):
        (tmp_path / fn).write_bytes(b"")
    rows, edges = ed.load_utkface(str(tmp_path), 0, 1)
    assert len(rows) == 2 and edges is ed.PROJECT_EDGES
    asian = next(r for r in rows if r["group"] == "Asian")
    assert asian["true_gender"] == "Woman" and asian["true_origin"] == "Trong nuoc"


def test_fit_age_calibration_fixes_regression_to_mean():
    # DeepFace don tuoi ve giua: tuoi doan = 0.5 * that + 15
    recs = [{"true_age_value": t, "pred_age_value": 0.5 * t + 15} for t in range(5, 80, 2)]
    cal = ed.fit_age_calibration(recs)
    assert abs(cal["a"] - 2.0) < 1e-6 and abs(cal["b"] + 30) < 1e-6
    assert cal["mae_after"] < 0.01 < cal["mae_before"]
    assert ed.fit_age_calibration(recs[:10]) is None


def test_isotonic_calibration_fixes_children_and_stays_monotonic():
    # mo hinh doan tre em (1-9 tuoi) thanh ~25 tuoi, nguoi lon dung
    recs = [{"true_age_value": t, "pred_age_value": 24 + t * 0.2} for t in range(1, 10) for _ in range(5)]
    recs += [{"true_age_value": t, "pred_age_value": t} for t in range(30, 70) for _ in range(5)]
    cal = ed.fit_age_calibration(recs)
    xs = [x for x, _ in cal["points"]]
    ys = [y for _, y in cal["points"]]
    assert ys == sorted(ys) and xs == sorted(xs)
    import numpy as np
    assert np.interp(24.2, xs, ys) < 3 and abs(np.interp(50, xs, ys) - 50) < 1


def test_calibration_never_turns_teen_or_adult_into_small_child(monkeypatch):
    import age_gender_estimator as age
    monkeypatch.setattr(age, "_AGE_CALIB", ([1.0, 15.0, 20.0, 22.0, 40.0], [1.0, 2.0, 5.0, 19.0, 31.0]))
    assert age.calibrate_age(20) == 13          # bang noi 5 tuoi, nhung khong keo duoi 13
    assert age.calibrate_age(10) == 10          # da doan < 13 thi theo bang hoac giu nguyen
    assert age.calibrate_age(40) == 31


def test_gender_reject_option_picks_smallest_threshold_reaching_target(tmp_path):
    import eval_demographics as ev
    recs = []
    for i in range(200):                    # do tin cay cao -> dung; thap -> sai mot nua
        conf = 50 + (i % 50)
        right = conf >= 70 or i % 2 == 0
        recs.append({"group": ["A", "B"][i % 2], "true_gender": "Man", "pred_gender": "Man" if right else "Woman",
                     "true_age": -1, "pred_age": -1, "gender_conf": conf})
    table = ev.reject_table(recs)
    assert table[0]["min_conf"] == 50 and table[0]["keep_pct"] == 100.0
    best = ev.choose_gender_threshold(table)
    assert best is not None and best["gender_acc"] >= 85 and best["keep_pct"] >= 70
    assert all(r["gender_acc"] < 85 for r in table if r["min_conf"] < best["min_conf"])
    # tep chi tiet cu (khong co cot do tin cay) -> khong lam gi
    p = tmp_path / "cu.csv"
    p.write_text("anh,nhom,gioi_that,gioi_doan\nx.jpg,A,Man,Man\n", encoding="utf-8")
    assert ev.gender_threshold_from_details(str(p), save=False) == 1


def test_engine_gender_threshold_defaults_off(tmp_path):
    import demographics_engine as de
    assert de.load_gender_min_conf(str(tmp_path / "khong_co.json")) == 0.0
    f = tmp_path / "g.json"
    f.write_text('{"min_conf": 70}', encoding="utf-8")
    assert de.load_gender_min_conf(str(f)) == 70.0
