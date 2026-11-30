# Kết quả đo độ chính xác nhận diện (FR-09, NFR-08)

- Thời điểm: 20:20 30/11/2026 · tập dữ liệu: **fairface** · InsightFace buffalo_s: tìm mặt SCRFD + genderage cắt chuẩn 1.5x (cách nhận diện v2, có hiệu chỉnh tuổi), qua age_gender_estimator.py
- Số ảnh: 2000 · tìm thấy khuôn mặt: 1998 (99.9%)

| Chỉ tiêu | Kết quả | Yêu cầu | Đánh giá |
|---|---|---|---|
| Giới tính đúng | 77.5% | ≥ 85% | CHƯA ĐẠT |
| Nhóm tuổi đúng nhóm | 33.8% | ≥ 55% | CHƯA ĐẠT |
| Nhóm tuổi sai không quá 1 nhóm | 74.6% | ≥ 85% | CHƯA ĐẠT |
| Chênh lệch giới tính giữa các nhóm (NFR-08) | 14.8% | ≤ 5 điểm % | CHƯA ĐẠT |
| Trong nước / nước ngoài (tham khảo) | 95.0% | – | nhãn suy từ chủng tộc, không phải quốc tịch |

## Độ chính xác giới tính theo nhóm

| Nhóm | Số ảnh | Giới tính đúng |
|---|---|---|
| Black | 302 | 72.8% |
| East Asian | 265 | 74.0% |
| Giới tính thật: Nam | 1034 | 78.3% |
| Giới tính thật: Nữ | 964 | 76.7% |
| Indian | 259 | 76.8% |
| Latino_Hispanic | 330 | 80.6% |
| Middle Eastern | 217 | 87.6% |
| Southeast Asian | 251 | 73.7% |
| White | 374 | 78.3% |

## Nếu bỏ kết quả có độ tin cậy thấp (ghi “Không xác định”)

| Độ tin cậy tối thiểu | Giữ lại | Giới tính đúng | Chênh lệch nhóm |
|---|---|---|---|
| 50% | 100.0% | 77.5% | 14.8 điểm |
| 55% | 95.4% | 78.4% | 15.1 điểm |
| 60% | 90.6% | 79.3% | 15.3 điểm |
| 65% | 86.7% | 80.6% | 13.9 điểm |
| 70% | 83.3% | 81.7% | 14.4 điểm |
| 75% | 79.7% | 82.4% | 14.1 điểm |
| 80% | 75.6% | 83.7% | 12.6 điểm |
| 85% | 69.9% | 85.3% | 13.5 điểm |
| 90% | 63.5% | 86.2% | 13.1 điểm |
| 95% | 54.1% | 88.7% | 12.0 điểm |

Dùng `--save-gender-threshold` (hoặc `--gender-threshold-from <tệp _chitiet.csv>`) để camera áp dụng ngưỡng nhỏ nhất đạt ≥ 85% mà vẫn giữ ≥ 70% số mặt.

Ảnh không tìm thấy khuôn mặt được tính vào độ phủ, không tính vào độ chính xác (tương ứng BRULE-06: kết quả không chắc chắn ghi là “Không xác định”). Nhóm dưới 20 ảnh không dùng để tính chênh lệch NFR-08.
