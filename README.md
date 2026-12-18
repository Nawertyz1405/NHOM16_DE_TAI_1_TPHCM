# Hồi quy tuyến tính có chính quy hóa và phân tích độ chệch – phương sai

**Ứng dụng: Dự báo nồng độ PM2.5 trung bình ngày kế tiếp tại TP. Hồ Chí Minh**

Bài tập lớn Học máy cơ bản · Đề tài 1 · Nhóm 16 · Trường Đại học Giao thông Vận tải · 2026

[ Notebook Phần D ](notebooks/Phan_D.ipynb) · [ Datasheet ](docs/DATASHEET_TPHCM.md) · [ Model Card ](docs/MODEL_CARD_PM25.md) · [ Tái lập ](docs/HUONG_DAN_TAI_LAP.md)

**Website dự báo:** https://pm25-hcm.pages.dev — mã nguồn trong thư mục [`web/`](web/) (chạy: `cd web && pip install -r requirements.txt && python app.py`).

## Dự án dùng để làm gì

Đề tài nghiên cứu cách dùng hồi quy tuyến tính có chính quy hóa (Ridge, Lasso, Elastic Net) để dự báo bụi mịn PM2.5 ngày kế tiếp tại TP.HCM, và giải thích vì sao chính quy hóa giúp mô hình bớt quá khớp (đánh đổi độ chệch – phương sai).

- Phần A–C: lý thuyết và thực nghiệm có thể chạy lại, kiểm chứng kết quả.
- Phần D: ứng dụng thực tế — thu thập dữ liệu trạm đo và thời tiết, chọn mô hình, dự báo ngày t+1.
- `web/`: website cho người dùng chọn ngày và xem dự báo, dùng đúng mô hình của Phần D.

## Cài và chạy

**Google Colab:** mở notebook trong `notebooks/` và chạy lần lượt từ trên xuống. Phần D cần `OPENAQ_API_KEY`, đặt trong Colab Secrets.

**Trên máy (Python 3.11):**

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
python -m pip install -r docs/requirements.txt
bash scripts/reproduce.sh --part A   # thay A bằng B, C hoặc D
```

Kiểm tra kho trước khi chạy: `python scripts/verify_repository.py`.

## Cách dùng

- `notebooks/`: Phần A, B, C (lý thuyết và thực nghiệm hồi quy có chính quy hóa), Phần D (ứng dụng dự báo PM2.5).
- Ở Phần D, chạy D1–D5 lần đầu; muốn đổi ngày dự báo thì chỉ chạy lại D4.8 và nhập ngày `t`.
- Kết quả nằm trong `results/`; hướng dẫn tái lập đầy đủ ở [docs/HUONG_DAN_TAI_LAP.md](docs/HUONG_DAN_TAI_LAP.md).

Tài liệu chi tiết (quy trình nghiên cứu, kết quả, dữ liệu, nhóm thực hiện): [docs/CHI_TIET.md](docs/CHI_TIET.md) · [ACCEPTANCE_REPORT.md](ACCEPTANCE_REPORT.md)
