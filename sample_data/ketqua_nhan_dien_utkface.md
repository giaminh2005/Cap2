# Kết quả đo độ chính xác nhận diện (FR-09, NFR-08)

- Thời điểm: 20:34 30/11/2026 · tập dữ liệu: **utkface** · InsightFace buffalo_s: tìm mặt SCRFD + genderage cắt chuẩn 1.5x (cách nhận diện v2, có hiệu chỉnh tuổi), qua age_gender_estimator.py
- Số ảnh: 2000 · tìm thấy khuôn mặt: 1999 (100.0%)

| Chỉ tiêu | Kết quả | Yêu cầu | Đánh giá |
|---|---|---|---|
| Giới tính đúng | 85.7% | ≥ 85% | ĐẠT |
| Nhóm tuổi đúng nhóm | 36.6% | ≥ 55% | CHƯA ĐẠT |
| Nhóm tuổi sai không quá 1 nhóm | 74.9% | ≥ 85% | CHƯA ĐẠT |
| Chênh lệch giới tính giữa các nhóm (NFR-08) | 9.0% | ≤ 5 điểm % | CHƯA ĐẠT |
| Trong nước / nước ngoài (tham khảo) | 95.9% | – | nhãn suy từ chủng tộc, không phải quốc tịch |

## Độ chính xác giới tính theo nhóm

| Nhóm | Số ảnh | Giới tính đúng |
|---|---|---|
| Asian | 282 | 82.3% |
| Black | 366 | 91.3% |
| Giới tính thật: Nam | 1041 | 83.8% |
| Giới tính thật: Nữ | 958 | 87.9% |
| Indian | 349 | 88.5% |
| Others | 159 | 84.9% |
| White | 843 | 83.5% |

## Nếu bỏ kết quả có độ tin cậy thấp (ghi “Không xác định”)

| Độ tin cậy tối thiểu | Giữ lại | Giới tính đúng | Chênh lệch nhóm |
|---|---|---|---|
| 50% | 100.0% | 85.7% | 9.0 điểm |
| 55% | 97.8% | 86.2% | 9.8 điểm |
| 60% | 95.8% | 86.4% | 9.8 điểm |
| 65% | 94.2% | 87.0% | 10.3 điểm |
| 70% | 91.9% | 87.9% | 10.1 điểm |
| 75% | 89.8% | 88.5% | 8.9 điểm |
| 80% | 87.2% | 89.4% | 8.8 điểm |
| 85% | 84.4% | 89.8% | 8.9 điểm |
| 90% | 80.9% | 90.6% | 9.9 điểm |
| 95% | 74.0% | 92.2% | 9.9 điểm |

Dùng `--save-gender-threshold` (hoặc `--gender-threshold-from <tệp _chitiet.csv>`) để camera áp dụng ngưỡng nhỏ nhất đạt ≥ 85% mà vẫn giữ ≥ 70% số mặt.

Ảnh không tìm thấy khuôn mặt được tính vào độ phủ, không tính vào độ chính xác (tương ứng BRULE-06: kết quả không chắc chắn ghi là “Không xác định”). Nhóm dưới 20 ảnh không dùng để tính chênh lệch NFR-08.
