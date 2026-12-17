# Web dự báo PM2.5

[Truy cập website](https://pm25-nhom16-hcm.onrender.com)
Giữ nguyên notebook và Git gốc. Chạy `python -m pip install -r requirements.txt`, sau đó `python app.py`, mở http://127.0.0.1:8000. Python 3.10+.
Giao diện chỉ nhập ngày t, tự chọn trạm theo số đo hợp lệ đúng ngày t; nếu trùng ưu tiên nhiều giờ đo hơn, sau đó mã trạm nhỏ hơn, không có bộ chọn trạm hay thông số mô hình. Giữ nguyên thuật toán chọn theo RMSE rolling-origin và dự báo của web V1. Ngày t phải có số đo hợp lệ. Dữ liệu thực đo ngày t+1 chỉ đọc sau dự báo để tính sai số tuyệt đối, tương đối, chênh AQI và mức; ngày thiếu giờ có ghi chú. Màu theo sáu mức VN_AQI, lời khuyên tham khảo. Không đại diện toàn TP.HCM, không phải cảnh báo chính thức. Snapshot D3 không cập nhật trực tuyến. Chưa xác minh quyền phân phối công khai. 

V4: Mở rộng cảnh báo, định nghĩa nhóm nhạy cảm và lời khuyên theo sáu mức AQI. Không thay đổi thuật toán. Khuyến nghị tham khảo, không thay thế tư vấn y tế.

V5: thêm weather_daily.csv tổng hợp từ D1_05_KHI_TUONG_THEO_GIO.csv trong Git V2 theo UTC+7, cùng trạm với dự báo. Gió km/h, hướng tổng hợp vector. Hiển thị t+1, t, t−7; không dùng khí tượng t+1 để huấn luyện/dự báo. Không cập nhật trực tuyến.

## Bản Cloudflare (Workers Static Assets, gói Free)

Thư mục `cloudflare/` chứa website tĩnh mới, không cần máy chủ Python:

- `scripts/precompute.py` chạy **chính** `app.py`/`core.py` cho mọi ngày t có số đo hợp lệ (2016-11-10 → 2026-11-30) và lưu kết quả JSON. Vì dữ liệu là bản chụp cố định, kết quả mỗi ngày là xác định; site không cài lại thuật toán bằng ngôn ngữ khác.
- `scripts/build_series.py` tạo chuỗi PM2.5 thực đo và dự báo cho biểu đồ.
- `scripts/verify_parity.py` đối chiếu từng ngày mẫu giữa web Flask gốc và JSON (giá trị, AQI, mức), và đối chiếu với notebook D4 (trạm 7440, t = 2023-07-16: Elastic Net 14,82 µg/m³, 1 927 mẫu).
- Workflow `.github/workflows/cloudflare.yml` tính 24 phần song song, đối chiếu, rồi deploy khi có secret `CLOUDFLARE_API_TOKEN`.

Chạy thử cục bộ: `python cloudflare/scripts/precompute.py --out cloudflare/public/data --days 2026-11-22`, `ALLOW_MISSING=1 python cloudflare/scripts/build_series.py --out cloudflare/public/data`, rồi `cd cloudflare && npx wrangler dev`.

Website Render cũ vẫn giữ nguyên cho tới khi bản Cloudflare được nghiệm thu.

## Triển khai Render
Chỉ chia sẻ dữ liệu khi đã xác minh quyền phân phối. Tạo repository riêng tư, tải các file trong thư mục này lên thư mục gốc. Trong Render chọn New > Web Service, kết nối repository, chọn Python, Build Command `pip install -r requirements.txt`, Start Command `gunicorn --workers 1 --threads 2 --timeout 180 --bind 0.0.0.0:$PORT app:app`. Kiểm tra chi phí và quyền truy cập trước khi triển khai. Không cần sửa notebook gốc. Dữ liệu là bản chụp lưu sẵn, không cập nhật trực tuyến.


## Nguồn và quyền sử dụng dữ liệu

Ứng dụng đọc hai tệp `features.csv` và `weather_daily.csv` từ bản ZIP nghiên cứu.
Bản web thử nghiệm trong repository Private lưu hai bản chụp CSV nguyên gốc dưới
dạng gzip/base64. Khi chạy cục bộ, ứng dụng cũng chấp nhận CSV gốc cạnh `app.py`.
Website mặc định không yêu cầu đăng nhập. Nếu cần giới hạn truy cập, đặt `PM25_REQUIRE_LOGIN=true` và `PM25_DEMO_PASSWORD` trên Render; tài khoản là `demo`.
Repository web và tệp dữ liệu gốc vẫn được giữ riêng tư. Cần xác minh quyền sử dụng và phân phối dữ liệu.

- CMT8 (3276359): Thomas Versteeg / AirGradient qua OpenAQ. Trang trạm ghi CC BY 4.0.
  Dữ liệu gốc theo giờ đã được tổng hợp và xử lý cho nghiên cứu.
  https://explore.openaq.org/locations/3276359
- US Diplomatic Post: Ho Chi Minh City (7440): OpenAQ không liệt kê giấy phép
  trên trang trạm. Cần đối chiếu quyền cho đúng nguồn và giai đoạn của số đo.
  https://explore.openaq.org/locations/7440
- Open-Meteo / Copernicus ERA5: CC BY 4.0. Nhóm tổng hợp theo ngày, giờ Việt Nam.
  https://open-meteo.com/en/license
- NASA FIRMS VIIRS: nhóm dùng điểm cháy để tạo đặc trưng. Báo cáo chưa xác minh
  nguồn và quyền phân phối GeoTIFF dùng để tạo lưới đất lúa `rice_grid_HCM.npz`.
  Các đặc trưng kết hợp với lưới này có trong `features.csv`.
