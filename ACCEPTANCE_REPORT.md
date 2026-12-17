# Hồ sơ nghiệm thu – Nhóm 16 · Đề tài 1 · Dự báo PM2.5 TP.HCM

**Ngày:** 17/12/2026 · **Baseline:** zip nhận được (sha256 `5374b7c1…`) · Loại dự án: **nghiên cứu học máy (notebook)** – được giữ nguyên bản chất, không chuyển thành ứng dụng web.

## Kết luận: **CHẤP NHẬN CÓ ĐIỀU KIỆN** – Phần A, B, C tái lập được trên môi trường sạch; Phần D chưa chạy lại vì cần OpenAQ API key của nhóm.

## Đã có minh chứng
| Hạng mục | Kết quả | Nguồn |
|---|---|---|
| Chạy lại toàn bộ notebook Phần A, B, C từ đầu (môi trường sạch, phiên bản cố định) | **3/3 EXECUTION PASS** | `reproduction/evidence/rerun_20261217/execution_summary.txt` |
| Đối chiếu 20 tệp CSV kết quả A–C với kết quả đã nộp | **16 khớp tuyệt đối, 4 khớp trong sai số dấu phẩy động (rtol 1e-9)**, 0 sai lệch thực chất | `reproduction/evidence/rerun_20261217/CSV_COMPARISON_ABC.csv` |
| Kiểm tra cấu trúc kho + SHA-256 toàn bộ tệp | PASS (sau khi sửa manifest lỗi thời) | `python scripts/verify_repository.py` |
| Không có khóa API/secret trong kho | Đạt (`.gitignore` chặn `*api_key*`, `*token*`, `.env`; quét thủ công) | – |
| Tài liệu nghiên cứu (Datasheet, Model Card, pháp lý dữ liệu, hướng dẫn tái lập) | Có sẵn từ nhóm, đã rà soát | `docs/` |

## Lỗi phát hiện và xử lý
| ID | Mức | Mô tả | Xử lý |
|---|---|---|---|
| N16-01 | Cao | `docs/FILE_MANIFEST_SHA256.csv` lỗi thời: 9 tệp (README, 4 notebook, NGUON_FILE.csv, 3 script) không khớp SHA-256 ⇒ không chứng minh được tính toàn vẹn bản nộp | Thêm `scripts/make_manifest.py`, `verify_repository.py` đối chiếu SHA-256; tạo lại manifest |
| N16-02 | Cao | `requirements.txt` không cố định phiên bản; cài mới sẽ lấy pandas 3.x / scikit-learn 1.10 khác môi trường đã nghiệm thu | Cố định phiên bản đúng như `requirements_versioned_runtime.txt` (+ nbconvert, ipykernel) |
| N16-03 | Thấp | `run_notebooks.py` lỗi khi chạy song song hai phần trong cùng giây (trùng thư mục) | Thêm PID vào mã lượt chạy |

## Điều kiện còn lại
| # | Hạng mục | Trạng thái | Cần gì |
|---|---|---|---|
| 1 | Chạy lại Phần D (thu thập OpenAQ, D1–D5) | **BLOCKED** | `OPENAQ_API_KEY` của nhóm – đặt biến môi trường trên máy của bạn rồi chạy `bash scripts/reproduce.sh --part D`; **không gửi khóa qua trò chuyện** |
| 2 | Website Streamlit/Render | **Ngoài phạm vi gói nhận được** | Mã web nằm ở nhánh `streamlit-web`, không có trong zip |
| 3 | Quyền phân phối dữ liệu (OpenAQ, FIRMS, lưới lúa) | Chờ xác minh (nhóm đã ghi nhận trong `docs/DAO_DUC_PHAP_LY_DU_LIEU.md`) | Xác nhận giấy phép từng nguồn |
| 4 | Cloudflare / D1 | **Không áp dụng** | Dự án là notebook nghiên cứu, không có backend/database vận hành |
