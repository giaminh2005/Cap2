# Phân tích và phương án cải thiện độ chính xác AI — SmartCau

Tài liệu này rà soát toàn bộ chuỗi xử lý AI, chỉ ra điểm yếu gây sai số, ghi lại những gì **đã làm trong code** và đề xuất các phương án tiếp theo theo mức công sức. Mọi con số nghiệm thu phải đo bằng `tools/eval_counting.py` và `tools/eval_demographics.py` trên dữ liệu của nhóm, không lấy số công bố của mô hình làm kết quả.

## 1. Chuỗi xử lý hiện tại

| Bước | Thành phần | Điểm yếu chính |
|---|---|---|
| Phát hiện người | YOLOv8n (bản nhỏ nhất), ảnh 640 px | Bỏ sót người ở xa, người bị che khi đông |
| Theo dõi | BoT-SORT | Đổi ID khi hai người đi sát nhau → đếm lặp hoặc bỏ sót lượt qua vạch |
| Đếm vào/ra | Điểm chân qua vạch, có vùng đệm | Phụ thuộc vị trí vạch và góc camera |
| Tìm mặt | **SCRFD (det_500m.onnx)** dò mặt trong vùng đầu lấy từ keypoint YOLO-pose, ở độ phân giải gốc; dự phòng: cắt theo keypoint, rồi DeepFace + YuNet | Mặt rất nhỏ, nghiêng, nhòe: có cổng chất lượng mặt và trọng số theo cỡ mặt (mục 2) |
| Giới tính, tuổi | **InsightFace (buffalo_s ONNX)** [Mặc định] + **DeepFace (VGG-Face)** [Dự phòng] | Tối ưu cho người châu Á qua ONNX Runtime (~4 ms/mặt), tự fallback DeepFace nếu thiếu ONNX |
| Trong / ngoài nước | DeepFace race (6 nhóm) → `asian` = Trong nước/châu Á, còn lại = Quốc tế | **Không thể** suy ra quốc tịch từ khuôn mặt; khách Việt, Hàn, Nhật, Trung bị gộp. Cách bật: mục "Bật / kiểm tra phần nguồn khách" bên dưới |

## 2. Đã làm trong code (dùng ngay)

1. **InsightFace đúng chuẩn thư viện gốc** (`ai_engine/insight_face.py`, PR #20):
   - Dò mặt bằng SCRFD `det_500m.onnx`, cắt khung mặt × 1,5 lần, đưa ảnh gốc 96×96 (không CLAHE) vào `genderage.onnx`. Đây đúng cách mô hình được huấn luyện; trước đây cắt mặt quá sát + CLAHE nên sai nhiều. Kết quả khớp thư viện `insightface` 6/6 mặt trên ảnh mẫu.
   - Chỉ cần `onnxruntime`. Hai tệp `det_500m.onnx` và `genderage.onnx` để trong `ai_engine/models/buffalo_s/` hoặc `~/.insightface/models/buffalo_s/`; thiếu thì tự tải `buffalo_s.zip`.
   - Trên camera: dò mặt trong vùng đầu (theo keypoint) ở độ phân giải gốc, nên bắt được cả mặt nhỏ / ở xa.
   - Tự động fallback về DeepFace (`SMARTCAU_DEMOGRAPHICS_BACKEND=deepface`) nếu máy chưa có mô hình ONNX.
2. **Cổng chất lượng khuôn mặt** (`ai_engine/visitor_profiler.py`, `face_quality`): chỉ đưa khung hình vào phân tích khi khoảng cách hai mắt ≥ 9 px (`MIN_EYE_PX`, trước là 18 px; mặt nhỏ vẫn được bỏ phiếu nhưng trọng số thấp hơn, `face_size_weight`), mũi nằm giữa hai mắt (nhìn gần thẳng), độ nét Laplacian ≥ 45.0 và chiều cao khung người ≥ 130 px. Trên camera hiện gợi ý *Lại gần camera hơn / Chờ nhìn thẳng / Hình bị nhòe*. Tắt bằng `--no-face-gate`.
3. **Bỏ phiếu theo thời gian có trọng số** (`ai_engine/demographics_engine.py`):
   - Cửa sổ bỏ phiếu 8 phiếu gần nhất (`VOTE_WINDOW = 8`), cần tối thiểu 4 phiếu chất lượng (`MIN_VOTES_BEFORE_READY = 4`).
   - Ngưỡng chốt kết quả tin cậy nâng lên 75% (`CONFIDENCE_THRESHOLD = 0.75`), dưới mức này ghi "Không xác định" (BRULE-06).
   - Trọng số phiếu tính theo công thức `(độ chắc - 50%) / 50%` × trọng số cỡ mặt để triệt tiêu ảnh hưởng của khung hình mờ/nghiêng/quá xa.
   - Phân tích mỗi 0,12 giây / người (`analyze_interval`), đã chốt thì 1,5 giây.
   - **Khách đi nhanh**: vào cầu / ra khỏi hình khi chưa đủ 4 phiếu thì vẫn lưu kết quả đang nghiêng về nếu có ≥ 2 phiếu và độ tin cậy ≥ 70% (BRULE-06); dưới mức đó ghi "Không xác định".
4. **Hiệu chỉnh tuổi đơn điệu** (`age_gender_estimator.calibrate_age`, PR #21, #22): bảng tra tuổi dự đoán → tuổi thật học bằng hồi quy đơn điệu (isotonic/PAV) trên UTKFace, lưu sẵn trong repo `ai_engine/calibration/age_calibration.json`, camera tự áp dụng. Có chặn dưới 13 tuổi (`MIN_CALIBRATED_AGE`) để người lớn không bị kéo thành trẻ em.
   ```bash
   # hoc lai tu file chi tiet da co, khong can chay lai nhan dien
   python tools/eval_demographics.py --calibrate-from ketqua_nhan_dien_utkface_chitiet.csv
   # hoac chay nhan dien + hoc luon
   python tools/eval_demographics.py --dataset utkface --images D:/UTKFace --limit 3000 --save-calibration
   ```
   Sau khi học, đo lại trên **tập ảnh khác** (FairFace) để có số nghiệm thu trung thực.
5. **Chọn bộ tìm mặt** `--face-detector retinaface`: chính xác hơn YuNet với mặt nghiêng, nhỏ, nhưng chậm hơn vài lần.
6. **Phát hiện người tốt hơn**: thêm `--imgsz 960` (hoặc 1280) và `--model yolov8s.pt` / `yolo11s.pt` (bản pose: `yolov8s-pose.pt`).
7. **Bộ theo dõi chỉnh riêng cho dòng người đi bộ** (`ai_engine/trackers/smartcau_botsort.yaml`): giữ ID tới khoảng 4 giây khi bị che, ngưỡng tạo ID mới cao hơn để giảm ID ảo. Đây là cấu hình mặc định.

### Bật / kiểm tra phần nguồn khách (Trong nước/châu Á · Quốc tế) trên camera

Phần này **bật sẵn**: chỉ cần chạy camera **không** có cờ `--no-origin`.

1. Cài thư viện (một lần): `pip install deepface tf-keras tensorflow`, **rồi chạy ngay** `python tools/sua_opencv.py` (DeepFace hay cài kèm OpenCV 5 bản không có cửa sổ, lệnh này tự gỡ và cài lại OpenCV 4). Máy đã có DeepFace rồi thì bỏ qua bước này. Lần chạy đầu DeepFace tự tải mô hình chủng tộc `race_model_single_batch.h5` (~537 MB) vào `C:\Users\<tên>\.deepface\weights\`; cần mạng, chờ vài phút.
2. Chạy camera bình thường, ví dụ `python ai_engine/camera_bridge.py --camera-id 1 --source 0`. Terminal phải in dòng `Nhận diện giới tính, tuổi (...), trong nước/châu Á - quốc tế: BẬT.` Nếu dòng này thiếu đoạn "trong nước/châu Á - quốc tế" là lệnh đang có `--no-origin`.
3. Đứng trước camera: dòng thứ 3 dưới khung người hiện **Trong nước/châu Á** hoặc **Quốc tế** (khi chưa đủ phiếu thì để trống).
4. Đi qua vạch vào: hồ sơ lưu cột `origin` = `Trong nuoc` / `Nuoc ngoai` (hoặc trống nếu chưa chắc). Xem ở trang **Cơ cấu khách** (biểu đồ nguồn khách) và **Lịch sử lượt khách** (cột + bộ lọc nguồn khách).
5. Máy yếu thì có thể thêm `--no-origin` để nhanh hơn, nhưng khi đó cột nguồn khách sẽ trống.

Cách gộp: DeepFace trả 6 nhóm (`asian`, `indian`, `black`, `white`, `middle eastern`, `latino hispanic`) → `region_mapping.py` gộp `asian` thành "Dong A / Noi dia" → `Trong nuoc`; 5 nhóm còn lại → `Nuoc ngoai`. Nhóm thắng phải chiếm ≥ 55% phiếu (`ORIGIN_MIN_SHARE`). Mô hình chủng tộc chỉ chạy tối đa 4 lần mỗi người (`RACE_VOTES`). Đã kiểm tra thật ngày 30/11/2026 trên ảnh mẫu `t1.jpg` của InsightFace: 6/6 mặt chạy được, khách đi qua vạch được lưu `origin = Nuoc ngoai`, nhãn "Quốc tế".

### Kết quả đo (máy nhóm, 30/11/2026, sau PR #20–#22)

| Tập | Giới tính | Tuổi đúng nhóm | Tuổi lệch ≤ 1 nhóm |
|---|---|---|---|
| UTKFace 2000 ảnh | 85,7% (đạt) | 33% | 72% |
| FairFace 2000 ảnh, trước hiệu chỉnh | 77,5% | 27% | 67% |
| FairFace 2000 ảnh, sau hiệu chỉnh (có chặn dưới 13 tuổi) | 77,5% | 33,8% | 74,6% |
| UTKFace 2000 ảnh, đo lại 20:34 30/11 (bản chốt) | 85,7% (đạt) | 36,6% | 74,9% |

Chênh lệch giữa các nhóm khách (NFR-08) còn khoảng 14,8 điểm. Sai nhiều nhất ở trẻ dưới 10 tuổi. Nếu tuổi vẫn dưới 55% thì bước tiếp theo là mô hình huấn luyện trên FairFace (B3).

### Cấu hình khuyến nghị theo máy

| Máy | Lệnh camera |
|---|---|
| Laptop thường, không GPU | `--imgsz 640` (mặc định, nhận diện bật sẵn) |
| Laptop có GPU NVIDIA | `--model yolov8s-pose.pt --imgsz 960 --face-detector retinaface` |
| Chỉ cần đếm, ưu tiên tốc độ | thêm `--no-demographics` |

## 3. Bố trí camera (ảnh hưởng lớn nhất, không tốn tiền)

- Đặt camera **cao 2,5–3 m**, nhìn xuống **15–30°**, quay về phía khách **đi tới** (thấy mặt khi vào cầu).
- Lối đi chiếm phần lớn khung hình. Mặt người lúc qua vạch nên rộng **≥ 60–80 px** (độ phân giải 1080p).
- Kẻ vạch **vuông góc với hướng đi**, ở chỗ người đi thành hàng (không ở chỗ đứng chụp ảnh). Tránh đặt vạch sát mép hình.
- Tránh ngược sáng; buổi tối cần đèn chiếu vào mặt khách, vì DeepFace kém rõ rệt khi thiếu sáng.

## 4. Phương án nâng cấp tiếp theo

| # | Phương án | Cải thiện | Công sức | Ghi chú |
|---|---|---|---|---|
| A1 | YOLO bản `s`/`m` + `imgsz 960` | Đếm người đông, ở xa | Thấp (đã có cờ) | Cần GPU để giữ ≥ 15 khung/giây (NFR-07) |
| A2 | Bật `with_reid: true` trong tệp tracker | Giảm đổi ID khi đông | Thấp | Chậm hơn; đo lại bằng `eval_counting.py` |
| A3 | Tinh chỉnh YOLO trên 300–500 khung hình quay tại Chùa Cầu (gán nhãn bằng Roboflow/CVAT) | Đếm sát thực tế hiện trường | Trung bình | Cách chắc chắn nhất để đạt sai số ≤ 10% khi nghiệm thu |
| B1 | Thay DeepFace bằng **InsightFace (buffalo_s, genderage.onnx)** | Giới tính, tuổi; nhanh hơn (~4ms) | **Đã hoàn thành** | Chạy ONNX Runtime, tự động fallback DeepFace |
| B2 | **MiVOLO** (dùng cả mặt và dáng người) | Tốt hơn hẳn khi mặt nhỏ / che một phần, đúng bối cảnh camera đám đông | Trung bình–cao | Mô hình trên Hugging Face; cần GPU |
| B3 | Mô hình huấn luyện cân bằng chủng tộc (**FairFace ResNet34**) | Giảm chênh lệch giữa nhóm khách (NFR-08) | Trung bình | Đúng tập FairFace mà Sprint 0 đã chọn |
| B4 | Tinh chỉnh trên ảnh khách Việt có đồng ý (mô hình đa nhiệm theo Sprint 0) | Tốt nhất cho khách Việt | Cao | Cần quy trình xin đồng ý, không lưu ảnh sau huấn luyện |
| C1 | Lấy tỷ lệ khách quốc tế từ **số vé quốc tế** (FR-15) hoặc **QR khai báo** | Số trong/ngoài nước **đúng** | Thấp–trung bình | Khuyến nghị thay cho ước lượng từ khuôn mặt |

Khuyến nghị cho học kỳ: làm **A1 + cổng chất lượng + hiệu chỉnh tuổi** (đã có), đo bằng 2 script, rồi chọn **B1 hoặc B3** nếu giới tính chưa đạt 85%. Với "trong/ngoài nước", nên ghi rõ trong báo cáo đây là ước lượng minh họa và đề xuất **C1** cho giai đoạn triển khai.

## 5. Quy trình đo để nghiệm thu

1. Quay **≥ 3 video** tại hai chân cầu: vắng, trung bình, đông (mỗi video 3–5 phút).
2. Hai người **đếm tay độc lập** lượt vào/ra mỗi video, lấy trung bình. Ghi vào `dem_tay.csv`.
3. Chạy `python tools/eval_counting.py --truth dem_tay.csv` để đo theo cấu hình mặc định của camera. Nếu camera chạy `--no-demographics` hoặc có tham số tùy chỉnh, dùng cùng các cờ `--no-demographics`, `--model`, `--conf`, `--imgsz`, `--max-width` và `--tracker` tương ứng. Dùng tệp `_events.csv` để tua tới từng lượt vào hoặc ra mà AI ghi nhận. Khi thử cấu hình khác, đặt `--out` riêng để giữ các kết quả so sánh.
4. Tải FairFace (tập val) và UTKFace, chạy `tools/eval_demographics.py` (trước và sau hiệu chỉnh tuổi), dán bảng `.md` vào báo cáo.
5. Ghi lại cấu hình đã chọn (model, imgsz, face-detector, vị trí vạch) để vận hành thử dùng đúng cấu hình đó.


## Cập nhật: tích hợp InsightFace và nhận diện Nam/Nữ nhanh, chính xác

| Vấn đề cũ | Nguyên nhân | Đã cải tiến trong code |
|---|---|---|
| Chậm khi dùng DeepFace | DeepFace phải tự tìm mặt trong cả khung người mỗi lần; chạy 3 mô hình (tuổi, giới tính, chủng tộc) mỗi lần | Tích hợp **InsightFace genderage.onnx** qua ONNX Runtime (~4 ms/khung). Cắt mặt sẵn 96×96 theo 2 mắt + mũi; mô hình chủng tộc DeepFace chỉ chạy tối đa 4 lần mỗi người; đã chốt kết quả thì phân tích thưa lại (1,5 giây) |
| Lấy nhầm mặt người bên cạnh | Chọn mặt "gần tâm khung người", mà tâm khung người nằm ngang bụng | Mặt cắt đúng theo keypoints của chính người đó |
| Mặt nghiêng, nhỏ → đoán sai | Mặt không được căn chỉnh đúng trường nhìn | Căn chỉnh affine xoay 2 mắt nằm ngang, cắt chuẩn 96×96 (InsightFace) hoặc 224×224 (DeepFace) |
| Một khung "55%" kéo sai kết quả | Trọng số phiếu = độ chắc (55% ≈ 99%) | Trọng số = (độ chắc − 50%) / 50%, cửa sổ 8 phiếu, cần ≥ 4 phiếu, ngưỡng tin cậy 75% |
| Ảnh mơ hồ | — | Dưới 85% chắc chắn thì phân tích thêm ảnh lật gương (TTA), lấy trung bình |

Thanh dưới cửa sổ camera hiện `mặt xx ms`: thời gian một lần phân tích mặt. Hệ thống mặc định ưu tiên sử dụng InsightFace ONNX để đạt độ chính xác cao cho khách châu Á và tự động chuyển sang DeepFace khi môi trường chưa có mô hình ONNX.

## Cập nhật 30/11/2026: ngưỡng tin cậy giới tính, trẻ em, ReID, luồng chủng tộc

### A1. Bỏ kết quả giới tính kém chắc chắn (tùy chọn, đo rồi mới bật)

Kết quả đo FairFace của nhóm cho thấy lỗi Nam↔Nữ **gần đối xứng giữa các nhóm**, nên không có nhóm nào cần chỉnh riêng. Cách cải thiện hợp lý là bỏ phiếu giới tính ở những khung mô hình không chắc chắn.

- `tools/eval_demographics.py` có thêm bảng "Bỏ kết quả kém chắc chắn": với từng ngưỡng 50–95%, cho biết độ chính xác còn lại và còn giữ được bao nhiêu % khách.
- Ngưỡng được chọn là **ngưỡng nhỏ nhất đạt ≥ 85% đúng mà vẫn giữ ≥ 70% khách**.
- Lưu ngưỡng (ghi `ai_engine/calibration/gender_threshold.json`):
  - Đo lại và lưu luôn: `python tools/eval_demographics.py --dataset fairface --save-gender-threshold`
  - Dùng tệp chi tiết đã có, không chạy lại mô hình: `python tools/eval_demographics.py --gender-threshold-from <tệp _chi_tiet.csv>`
- **Không có tệp thì camera chạy y như cũ.** Có tệp thì camera chỉ bỏ phiếu **giới tính** của khung kém chắc chắn. Phiếu tuổi giữ nguyên. Muốn tắt thì xóa tệp.

### A2. Trẻ em dưới 10 tuổi

Đo trên bộ dữ liệu: giới tính trẻ dưới 10 tuổi chỉ đúng **56,6% (FairFace)** và **61,3% (UTKFace)**, gần như đoán may rủi. Mô hình còn đoán phần lớn trẻ FairFace là 25–30 tuổi, nên lọc theo tuổi dự đoán chỉ nâng tổng thể từ 77,5% lên 77,9%. Vì vậy **không thêm luật riêng cho trẻ em** (dễ làm sai thêm). Giải pháp thật sự là mô hình được huấn luyện trên FairFace. Trên thực địa, nên đặt camera ngang tầm mặt người lớn để giảm mặt trẻ nhỏ, bị che.

### A3. ReID (nhận lại người sau khi bị che)

- Có thêm cấu hình `ai_engine/trackers/smartcau_botsort_reid.yaml` (BoT-SORT, `with_reid: true`, `model: auto`). Cấu hình này dùng luôn đặc trưng của mô hình YOLO đang chạy, không tải thêm mô hình.
- Bật bằng cờ `--reid` khi chạy camera, ví dụ `python ai_engine/camera_bridge.py --camera-id 1 --source 0 --reid`. **Mặc định vẫn tắt.**
- Nên so trước khi dùng thật: `python tools/eval_counting.py --truth <tệp đếm tay.csv>` rồi chạy lại cùng lệnh thêm `--reid --out ketqua_reid`. Chỉ bật nếu sai số thấp hơn và FPS vẫn đủ.

### B6. Mô hình chủng tộc chạy trên luồng riêng

Mô hình nguồn khách (DeepFace race) trước đây chạy chung với phân tích tuổi/giới tính, nên mỗi lần chạy mất khoảng **94 ms**. Nay nó chạy ở luồng riêng (hàng chờ 4 ảnh mặt), phần tuổi/giới tính chỉ còn khoảng **7 ms**. Hồ sơ khách chờ tối đa 1,2 giây để có nguồn khách rồi mới lưu. Muốn quay lại cách cũ: đặt biến môi trường `SMARTCAU_RACE_THREAD=0`.

### Kiểm tra máy trước buổi demo

`python tools/kiem_tra_may.py --camera 0` (thêm `--fix` để tự sửa OpenCV). Lệnh này in từng dòng ĐẠT / CẢNH BÁO / LỖI kèm cách sửa.

## Cập nhật 30/11/2026 (tối): đo lại đếm vào / ra, ReID không giúp

- Đo trên 3 video mẫu (`sample_data/eval_counting.csv`): **có ReID và không ReID cho kết quả giống hệt** (dong.mp4 đều 7 vào / 7 ra). Lỗi không nằm ở việc mất ID, nên không cần `--reid`, vốn chậm hơn nhiều trên máy yếu.
- Nguyên nhân chính: vạch `sample_data/eval_counting_line.json` nằm ở 93% chiều cao hình, sát mép dưới. Chân người đi gần camera bị cắt ở mép hình, khung người "giật" qua vạch rồi quay lại, sinh cặp vào + ra giả.
- Sửa: `LineCrossingCounter.confirm_sec = 0.3`, chỉ tính qua vạch khi điểm chân ở yên phía mới liên tục 0,3 giây. Kết quả: sai số trung bình lượt vào 13,9% → **8,3%**, lượt ra 33,3% → **25%**. Camera chậm đi 0,3 giây khi báo một lượt, không đáng kể.
- Lượt ra dong.mp4 còn 6 so với 4 đếm tay: 4 người đi vào khung từ mép phải phía dưới vạch rồi đi lên, hệ thống tính là qua vạch. Cần đếm tay lại theo đúng vạch đỏ (`python tools/xem_dem_video.py`) hoặc kẻ vạch giữa sàn cầu (khoảng 75–80% chiều cao hình) rồi đếm tay lại, dùng video 3–5 phút như sổ UAT yêu cầu.

## Hạn chế đã biết (chốt 30/11/2026)

Nhóm quyết định **giữ InsightFace buffalo_s** (nhanh, chạy được trên laptop, không ảnh hưởng đếm người trực tiếp) và ghi các chỉ tiêu dưới đây là **hạn chế đã biết**, không sửa trong MVP. Số liệu đo bằng `tools/eval_demographics.py`, 2.000 ảnh mỗi tập, tệp kết quả: `sample_data/ketqua_nhan_dien_fairface.md`, `sample_data/ketqua_nhan_dien_utkface.md`.

| Chỉ tiêu | Yêu cầu | FairFace (20:20 30/11) | UTKFace (20:34 30/11) | Kết luận |
|---|---|---|---|---|
| FR-09 giới tính đúng | ≥ 85% | 77,5% | **85,7%** | Đạt trên UTKFace, chưa đạt trên FairFace |
| FR-09 nhóm tuổi đúng nhóm | ≥ 55% | 33,8% | 36,6% | Hạn chế đã biết |
| FR-09 nhóm tuổi lệch ≤ 1 nhóm | ≥ 85% | 74,6% | 74,9% | Hạn chế đã biết |
| NFR-08 chênh lệch giới tính giữa các nhóm | ≤ 5 điểm | 14,8 điểm | 9,0 điểm | Hạn chế đã biết |
| Độ phủ (tìm thấy mặt) | tham khảo | 99,9% | 100% | |

Tham khảo: hệ thống ghi kết quả độ tin cậy dưới 75% là "Không xác định" (BRULE-06). Nếu chỉ tính các kết quả có độ tin cậy ≥ 75% thì giới tính đúng 82,4% (FairFace, giữ 79,7% số mặt) và 88,5% (UTKFace, giữ 89,8%). Con số này chỉ để tham khảo, không thay số nghiệm thu ở bảng trên.

Ảnh hưởng và cách xử lý tạm:
- Tỷ lệ giới tính trên trang Cơ cấu khách dùng được để xem xu hướng; **nhóm tuổi chỉ nên đọc ở mức rộng** (trẻ em / thanh niên / trung niên / cao tuổi), không dùng từng nhóm 10 tuổi để ra quyết định. Sai nhiều nhất ở trẻ dưới 10 tuổi.
- Chênh lệch giữa các nhóm khách (NFR-08) nghĩa là tỷ lệ Nam/Nữ của khách Đông Á, Đông Nam Á, châu Phi kém chính xác hơn khách châu Âu, Trung Đông (FairFace: 72,8–74,0% so với 78,3–87,6%).
- Không ảnh hưởng đếm người, cảnh báo Vàng/Đỏ, đối chiếu vé (các chức năng này không dùng tuổi / giới tính).
- Hướng nâng cấp sau MVP: mô hình huấn luyện trên FairFace (mục B3), đo lại bằng đúng lệnh trên trước khi thay.
