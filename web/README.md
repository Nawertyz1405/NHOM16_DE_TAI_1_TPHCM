# Website dự báo PM2.5 ngày kế tiếp tại TP.HCM

Thư mục `web/` của repo đề tài NHOM16 (trước đây là repo riêng `du_bao_pm2.5_ngay_ke_tiep_tai_hcm`, lịch sử commit được giữ nguyên).

Nhập ngày t, website dự báo nồng độ PM2.5 trung bình ngày t+1, mức VN_AQI và lời khuyên, kèm so sánh với số đo thực tế.

**Demo:** https://pm25-hcm.pages.dev (không cần đăng nhập)

## Dự án dùng để làm gì

Người dân TP.HCM muốn biết ngày mai không khí có ô nhiễm không để chủ động đeo khẩu trang, hạn chế ra ngoài. Website này:

- Dự báo nồng độ bụi mịn PM2.5 ngày kế tiếp từ dữ liệu trạm quan trắc và thời tiết, bằng mô hình học máy của đề tài NHOM16.
- Quy đổi sang mức VN_AQI có màu và lời khuyên cho từng nhóm người.
- So sánh dự báo với số đo thực tế để thấy độ chính xác của mô hình.

## Cài và chạy

Cần Python 3.10 trở lên.

```bash
cd web
python -m pip install -r requirements.txt
python app.py
```

Mở http://127.0.0.1:8000.

## Cách dùng

1. Chọn **Ngày muốn xem dự báo** – kết quả hiện ngay, mặc định là ngày mới nhất.
2. Xem giá trị dự báo, mức AQI, sai số so với thực đo và biểu đồ 30 ngày.

Dữ liệu đến 30/11/2026 là bản chụp nghiên cứu; sau đó số đo trạm CMT8 được cập nhật tự động mỗi sáng (`live/update_live.py`, workflow `PM2.5 live update`). Đây không phải cảnh báo chính thức.

Tài liệu chi tiết (bản Cloudflare, đối chiếu kết quả, nguồn dữ liệu): [docs/CHI_TIET.md](docs/CHI_TIET.md)
