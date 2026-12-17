# Hồi quy tuyến tính có chính quy hóa và phân tích độ chệch – phương sai

**Ứng dụng: Dự báo nồng độ PM2.5 trung bình ngày kế tiếp tại TP. Hồ Chí Minh**

Bài tập lớn Học máy cơ bản · Đề tài 1 · Nhóm 16 · Trường Đại học Giao thông Vận tải · 2026

[ Notebook Phần D ](../notebooks/Phan_D.ipynb) · [ Datasheet ](DATASHEET_TPHCM.md) · [ Model Card ](MODEL_CARD_PM25.md) · [ Tái lập ](HUONG_DAN_TAI_LAP.md)

## Demo và kiểm chứng (17/12/2026)

| Mục | Kết quả | Minh chứng |
|---|---|---|
| Website dự báo (bản ổn định, Cloudflare) | **https://pm25-hcm.pages.dev** — kết quả tính sẵn bằng mã web gốc, đối chiếu notebook D4 PASS | repo [du_bao_pm2.5_ngay_ke_tiep_tai_hcm](https://github.com/Nawertyz1405/du_bao_pm2.5_ngay_ke_tiep_tai_hcm) |
| Chạy lại notebook Phần A, B, C từ đầu (môi trường sạch, phiên bản cố định) | 3/3 PASS | `reproduction/evidence/rerun_20261217/execution_summary.txt` |
| Đối chiếu 20 tệp CSV kết quả A–C với bản đã nộp | 16 khớp tuyệt đối, 4 khớp trong sai số dấu phẩy động, 0 sai lệch thực chất | `reproduction/evidence/rerun_20261217/CSV_COMPARISON_ABC.csv` |
| Toàn vẹn kho (SHA-256, 250 tệp) | PASS | `python scripts/verify_repository.py` |
| Phần D (thu thập OpenAQ) | chưa chạy lại: cần `OPENAQ_API_KEY` của nhóm | [ACCEPTANCE_REPORT.md](../ACCEPTANCE_REPORT.md) |

Chi tiết lỗi phát hiện và xử lý: [ACCEPTANCE_REPORT.md](../ACCEPTANCE_REPORT.md) · [docs/QA_REPORT_2026-12-17.md](QA_REPORT_2026-12-17.md).


## Web dự báo PM2.5

**[Truy cập website dự báo PM2.5 tại TP. Hồ Chí Minh](https://pm25-hcm.streamlit.app)**

Website chính được triển khai trên Streamlit Community Cloud, sử dụng quy trình dự báo D4.8 của notebook Phần D. Người dùng chỉ cần chọn **ngày cần dự báo**; không cần nhập thông số mô hình hay API key.

### Chức năng

- Tự cập nhật dữ liệu PM2.5 từ OpenAQ và khí tượng từ Open-Meteo khi máy chủ có cấu hình API hợp lệ.
- Tự tính toán dự báo, hiển thị nồng độ PM2.5, VN_AQI và màu cảnh báo theo sáu mức chất lượng không khí.
- Hiển thị diễn biến dự báo, thông tin khí tượng, lời khuyên và đối chiếu với thực đo nếu có.
- Tải kết quả CSV; giao diện tiếng Việt, hỗ trợ điện thoại và máy tính.
- Tái sử dụng kết quả theo ngày và bộ dữ liệu được lưu tạm một giờ; chuẩn bị trước kết quả hôm nay và ngày mai khi có kết nối API.

### Nguyên lý và giới hạn

Web nhận ngày đích `t+1`, tự xác định ngày đầu vào `t`, sử dụng 37 đặc trưng và các hàm dự báo gốc D4.8. Cấu hình mặc định: Lasso, ngưỡng 12 giờ thực đo hợp lệ/ngày, tối đa 4 ngày thiếu; sáu mô hình vẫn được tính ở phía máy chủ. Nếu nguồn dữ liệu chưa đủ hoặc API lỗi, hệ thống thông báo thay vì tạo dữ liệu giả. Dữ liệu quan trắc có thể được công bố trễ; kết quả cho ngày quá khứ là dự báo hồi cứu. AQI chỉ đại diện thành phần PM2.5 tại trạm, không phải cảnh báo chính thức.

### Mã nguồn và kiểm thử

- [Mã nguồn web và hướng dẫn triển khai](https://github.com/Nawertyz1405/NHOM16_DE_TAI_1_TPHCM/tree/streamlit-web/web)
- [GitHub Actions – kiểm thử bản tối ưu](https://github.com/Nawertyz1405/NHOM16_DE_TAI_1_TPHCM/actions/runs/49208640503): 11/11 ca PASS trên Python 3.11 và 11/11 ca PASS trên Python 3.14. Kiểm thử tự động không thay thế xác minh API thật trên máy chủ.

[Website Cloudflare](https://pm25-hcm.pages.dev) và [bản Render cũ](https://pm25-nhom16-hcm.onrender.com) sử dụng bản chụp dữ liệu nghiên cứu đã lưu, không có đầy đủ chức năng cập nhật trực tuyến như bản Streamlit. Notebook vẫn là nguồn nghiên cứu chính. Quyền phân phối một số nguồn dữ liệu còn cần xác minh.

## 1. Tổng quan

Nghiên cứu kết nối lý thuyết hồi quy tuyến tính, chính quy hóa và độ chệch – phương sai với bài toán dự báo chuỗi thời gian. Mục tiêu chính là ước lượng PM2.5 trung bình ngày `t+1` từ thông tin quá khứ đến ngày `t`, kiểm soát rò rỉ dữ liệu tương lai và đánh giá ngoài mẫu theo thứ tự thời gian. Địa bàn TP.HCM thay cho Hà Nội theo phạm vi nhóm đã thống nhất với giảng viên.

| Phần | Nội dung | Mã nguồn | Kết quả |
| --- | --- | --- | --- |
| A | OLS, Ridge, Lasso, Elastic Net, GD, SGD và rolling-origin | [Notebook A](../notebooks/Phan_A.ipynb) | [Thực nghiệm A](../results/part_A/) |
| B | Sáu chứng minh lý thuyết và kiểm chứng số | [Notebook B](../notebooks/Phan_B.ipynb) | [Thực nghiệm B](../results/part_B/) |
| C | Năm bài tập tính tay và mô phỏng | [Notebook C](../notebooks/Phan_C.ipynb) | [Thực nghiệm C](../results/part_C/) |
| D | Thu thập, tiền xử lý, 37 đặc trưng, mô hình và đánh giá | [Notebook D](../notebooks/Phan_D.ipynb) | [Thực nghiệm D](../results/part_D/) |

## 2. Quy trình nghiên cứu

```mermaid
flowchart LR
    A[OpenAQ / Open-Meteo / FIRMS] --> B[D1: Thu thập]
    B --> C[D2: Tiền xử lý]
    C --> D[D3: Đặc trưng]
    D --> E[D4: Mô hình và dự báo]
    E --> F[D5: Đánh giá]
```

Bốn mô hình hồi quy tự cài đặt từ Phần A được so sánh với hai mô hình cơ sở: dự báo bền vững (Persistence) và trung bình khí hậu (Climatology). Siêu tham số được chọn trên dữ liệu kiểm định theo gốc thời gian trượt. Dữ liệu hai trạm được xử lý riêng.

| Nguồn | Vai trò |
| --- | --- |
| OpenAQ v3 | PM2.5 theo giờ, trạm 7440 và 3276359 |
| Open-Meteo / ERA5 | Khí tượng lịch sử, đặc trưng trễ 7 ngày |
| NASA FIRMS và lưới đất lúa | Chỉ báo điểm cháy và giai đoạn nghi đốt rơm rạ |

Trạm 7440 có cửa sổ 36 tháng từ 07/2019 đến 06/2022, độ phủ giờ 90,15%; CMT8 là trạm bổ sung có lịch sử ngắn hơn ba năm. Xem [hồ sơ dữ liệu](DATASHEET_TPHCM.md) để biết cách tính nhãn, phạm vi và giới hạn.

## 3. Kết quả đánh giá chính

**A1 — Thực nghiệm lặp:** 5 seed (42–46) × 5 mức số điều kiện, 25 bộ dữ liệu, mỗi bộ dùng cả QR và phương trình chuẩn. Tại κ = 10⁸, sai số hệ số trung bình ± SD mẫu lần lượt là 0,014337 ± 0,012015 và 1,181344 ± 0,748553. Xem [bảng thống kê A1](../results/part_A/A1/a1_condition_number_mean_sd.csv) và [báo cáo bổ sung](../results/part_A/A1/bao_cao_A1_5_lan.md).

RMSE (µg/m³), trung bình ± độ lệch chuẩn trên 5 khối kiểm tra ngoài:

| Mô hình | Trạm 7440 | CMT8 |
| --- | ---: | ---: |
| OLS | 7,077 ± 1,337 | 7,876 ± 1,994 |
| Ridge | 7,062 ± 1,347 | 7,501 ± 1,969 |
| Lasso | 7,083 ± 1,232 | 7,352 ± 1,808 |
| Elastic Net | 7,068 ± 1,359 | 7,377 ± 1,804 |
| Persistence | 7,864 ± 1,432 | 7,507 ± 2,146 |
| Climatology | 9,866 ± 1,674 | 10,253 ± 2,671 |

Nguồn: [D5_07 – Tổng hợp 5 khối](../results/part_D/D5/D5_07_TONG_HOP_5_KHOI_MEAN_SD.csv). Ridge có RMSE trung bình thấp nhất tại 7440; Lasso thấp nhất tại CMT8, nhưng chênh lệch nhỏ không chứng minh ưu thế thống kê. Đây là kết quả dự báo một bước hồi cứu, không phải hiệu năng đã xác nhận của dự báo nhiều bước.

## 4. Bắt đầu sử dụng

### Google Colab

1. Mở notebook cần chạy trong `notebooks/`.
2. Với Phần D, chuẩn bị dữ liệu FIRMS và lưới lúa từ `data/raw/` theo hướng dẫn notebook; cấp `OPENAQ_API_KEY` qua Colab Secrets hoặc biến môi trường.
3. Chạy D1–D5 theo thứ tự lần đầu. Để đổi ngày dự báo trong cùng phiên, chỉ chạy lại D4.8.
4. Nhập ngày `t` và giới hạn thiếu dữ liệu 1–7 ngày; chương trình dự báo ngày `t+1` và tự chọn nguồn đủ điều kiện. Chạy ô xuất ZIP cuối notebook để lưu kết quả.

D4.8 hỗ trợ cập nhật dữ liệu, dự báo đệ quy tối đa 8 bước, hiển thị AQI thành phần PM2.5, khí tượng tham khảo và đối chiếu thực đo. Ngưỡng vận hành mặc định 12/24 giờ chưa được chứng minh tối ưu. Cập nhật mỗi giờ chỉ hoạt động khi phiên Colab còn chạy. Xem [hướng dẫn chi tiết](HUONG_DAN_TAI_LAP.md).

### Môi trường cục bộ

```bash
python -m venv .venv
# Kích hoạt môi trường: source .venv/bin/activate (Linux/macOS)
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r docs/requirements.txt
python scripts/verify_repository.py
python scripts/test_openaq_limits.py
bash scripts/reproduce.sh --check-only
```

Chạy thực nghiệm bằng `bash scripts/reproduce.sh --part A` (thay A bằng B, C hoặc D). Phần D cần khóa API và dữ liệu đầu vào; xem [môi trường tham chiếu](../environment/README.md). Không lưu khóa thật vào Git.

## 5. Cấu trúc kho mã

```text
.
├── notebooks/       # Mã nguồn A–D
├── data/raw/        # Dữ liệu bổ sung, cache và nhật ký
├── results/         # Kết quả thực nghiệm đã lưu
├── docs/            # Đề bài, datasheet, model card và hồ sơ kiểm tra
├── environment/     # Hướng dẫn môi trường
├── scripts/         # Kiểm tra và tái lập
├── reproduction/    # Minh chứng kiểm thử
└── README.md
```

## 6. Tính tái lập và giới hạn

- Kết quả tái lập A–D của phiên bản trước được lưu tại [hồ sơ kiểm thử](TRANG_THAI_KIEM_THU.md). Bản tích hợp D hiện tại chưa được chạy lại toàn bộ sau khi hợp nhất client API.
- D5.9 đã có mã kiểm thử ngưỡng và số bước nhưng chưa có kết quả đầy đủ. Báo cáo 40 trang phản ánh nghiên cứu gốc, chưa biên tập phần mở rộng.
- Chưa xác minh độc lập thời điểm công bố từng bản ghi lịch sử. AQI chỉ là thành phần PM2.5, không đại diện toàn bộ TP.HCM hoặc cảnh báo sức khỏe chính thức.
- Quyền chia sẻ dữ liệu từng trạm và nguồn lưới lúa còn cần xác minh. Kho này phục vụ kiểm tra nội bộ; xem [đạo đức và pháp lý](DAO_DUC_PHAP_LY_DU_LIEU.md) và [kiểm tra trước công bố](KIEM_TRA_TRUOC_CONG_BO.md).

## 7. Nhóm thực hiện

| Thành viên | Mã sinh viên |
| --- | --- |
| Nguyễn Hải Yến | 232601068 |
| Nguyễn Yến Ngân | 232601036 |
| Nguyễn Thị Khánh Linh | 232631024 |

**Giảng viên hướng dẫn:** TS. Phạm Văn Khánh. Phân công, tài liệu tham khảo và phạm vi sử dụng AI được trình bày trong báo cáo nộp riêng. Website demo được quản lý riêng.

## Phiên bản dữ liệu hiện hành

V6 đồng bộ bản nhóm cung cấp `20261202T112244Z-1-001.zip` (19 tệp kết quả A, 104 tệp kết quả D). Xem [nguồn cập nhật V6](NGUON_CAP_NHAT_V6.md). Kết quả lưu là bản xuất của nhóm, không phải kết quả chạy lại client đã hợp nhất.

## Dữ liệu tập trung

Xem [danh mục dữ liệu](../data/README.md) và [ánh xạ nguồn](../data/NGUON_FILE.csv). Các bản sao D1–D3 và cache vận hành được bổ sung vào `data/`, giữ nguyên đường dẫn `results/` và notebook.

### Hồ sơ trạm quan trắc

Xem [tổng quan 20 trạm](../data/stations/TONG_QUAN_CAC_TRAM.md), danh sách chọn/loại và dữ liệu giờ/ngày tách theo từng trạm trong `data/stations/`.
