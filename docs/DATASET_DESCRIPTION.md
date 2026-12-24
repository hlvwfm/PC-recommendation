# Mô tả bộ dữ liệu

Dữ liệu gốc gồm CSV chi tiết linh kiện và màn hình của năm nhà bán lẻ cùng các tệp `ALL_*.csv` chứa thông số đã tách. Cột định danh tin bán là tên nguồn và URL sản phẩm. Mười nhóm được nhập là CPU, GPU, mainboard, RAM, SSD, HDD, PSU, case, tản nhiệt và màn hình.

## Số liệu ngày 25/12/2026

| Nội dung | Số lượng |
|---|---:|
| Linh kiện đang hiển thị | 10.580 |
| Trong đó có ở từ hai cửa hàng trở lên | 973 |
| Tin bán của năm cửa hàng | 12.249 |
| Tin bán có giá, đều ghi nhận ngày 21/12/2026 | 9.592 |
| Quan sát giá, không tính dữ liệu bên thứ ba | 21.142 |
| Lịch sử giá do bên thứ ba cung cấp, chưa kiểm chứng | 558.505 |
| Quan sát mô phỏng | 0 |

Các số này là của cơ sở dữ liệu dùng cho đồ án. Bản cài mới từ repo chỉ có dữ liệu CSV gốc, xem [README](../README.md).

Chế độ demo tạo thêm chuỗi giá mô phỏng 120 ngày và đánh dấu bằng `price_history.is_synthetic`. Chế độ live không hiển thị dữ liệu mô phỏng.

Bảng benchmark chưa có dữ liệu. Điểm hiệu năng trong gợi ý cấu hình lấy từ bảng tham chiếu CPU và GPU trong `recommendation/performance.py`, cộng với dung lượng RAM và ổ lưu trữ. Đây là điểm ước lượng, không phải kết quả đo của dự án.
