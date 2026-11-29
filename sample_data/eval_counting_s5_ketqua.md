# Kết quả đo sai số đếm người (NFR-02)

- Thời điểm: 14:00 29/11/2026 · mô hình: `yolov8n-pose.pt` · chế độ: lượt qua vạch
- Số video: 2 (Sprint 0 yêu cầu ≥ 3 video mật độ khác nhau)
- Cấu hình YOLO: `conf=0.35`, `imgsz=640`, `max_width=1280` (0 = giữ nguyên khung hình).
- Tracker: `ai_engine/trackers/smartcau_botsort.yaml`. Các kết quả dùng vạch của từng video trong CSV đếm tay.
- [Mốc từng lượt qua vạch](<eval_counting_s5_ketqua_events.csv>). Cột `second` tính từ đầu video theo FPS, `frame` bắt đầu từ 0, `track_id` có phạm vi trong từng clip.

| Video | Đếm tay in | Hệ thống in | Sai số in | Đếm tay out | Hệ thống out | Sai số out |
|---|---|---|---|---|---|---|
| worker-zone-detection.mp4 | 6 | 3 | 50.0% | 6 | 3 | 50.0% |
| face-demographics-walking.mp4 | 7 | 0 | 100.0% | 7 | 0 | 100.0% |

| Chỉ số | in | out |
|---|---|---|
| Sai số trên tổng | 76.9% | 76.9% |
| Sai số trung bình mỗi video | 75.0% | 75.0% |
| Sai số lớn nhất | 100.0% | 100.0% |

**MVP (≤ 15%): CHƯA ĐẠT** · **Nghiệm thu thực tế (≤ 10%): CHƯA ĐẠT**
