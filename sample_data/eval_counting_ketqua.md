# Kết quả đo sai số đếm người (NFR-02)

- Thời điểm: 13:42 20/11/2026 · mô hình: `yolov8n-pose.pt` · chế độ: lượt qua vạch
- Số video: 3 (Sprint 0 yêu cầu ≥ 3 video mật độ khác nhau)
- Cấu hình YOLO: `conf=0.35`, `imgsz=640`, `max_width=1280` (0 = giữ nguyên khung hình).
- Tracker: `ai_engine/trackers/smartcau_botsort.yaml`. Các kết quả dùng vạch của từng video trong CSV đếm tay.
- [Mốc từng lượt qua vạch](<eval_counting_ketqua_events.csv>). Cột `second` tính từ đầu video theo FPS, `frame` bắt đầu từ 0, `track_id` có phạm vi trong từng clip.

| Video | Đếm tay in | Hệ thống in | Sai số in | Đếm tay out | Hệ thống out | Sai số out |
|---|---|---|---|---|---|---|
| thua.mp4 | 2 | 2 | 0.0% | 0 | 0 | 0.0% |
| vua.mp4 | 4 | 3 | 25.0% | 4 | 3 | 25.0% |
| dong.mp4 | 6 | 7 | 16.7% | 4 | 7 | 75.0% |

| Chỉ số | in | out |
|---|---|---|
| Sai số trên tổng | 0.0% | 25.0% |
| Sai số trung bình mỗi video | 13.9% | 33.3% |
| Sai số lớn nhất | 25.0% | 75.0% |

**MVP (≤ 15%): CHƯA ĐẠT** · **Nghiệm thu thực tế (≤ 10%): CHƯA ĐẠT**
