# Mô tả bộ dữ liệu

Dữ liệu gốc gồm CSV chi tiết linh kiện và màn hình của năm nhà bán lẻ cùng các tệp `ALL_*.csv` chứa thông số đã tách. Cột định danh bản bán là tên nguồn và URL sản phẩm. Giá và ngày ưu tiên bản thu thập gốc. Dữ liệu bổ sung có thể chưa có ngày. Mười nhóm được nhập là CPU, GPU, mainboard, RAM, SSD, HDD, PSU, case, tản nhiệt và màn hình.

Chế độ demo tinh chỉnh một tập mẫu theo 120 ngày và đánh dấu `price_history.is_synthetic`. Danh mục và giá tham chiếu vẫn lấy từ bản lưu gốc. Snapshot ghi thời điểm nguồn quan sát. Chi tiết lịch sử cho phép xem riêng các quan sát thực.

Các trường benchmark chưa có bộ dữ liệu có nguồn để nhập. Điểm nội bộ trong cấu hình dựa trên số nhân, VRAM và dung lượng được ghi rõ là điểm ước lượng.
