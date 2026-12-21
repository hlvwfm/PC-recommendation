# Thuật toán đề xuất cấu hình

CP-SAT chọn một sản phẩm cho CPU, mainboard, GPU, RAM, SSD, PSU, case và tản nhiệt. Kiểm tra ngân sách bằng giá nguyên VND và loại các cặp có ràng buộc mâu thuẫn. Các ứng viên có dấu hiệu là phụ kiện, máy hoàn chỉnh hoặc hàng đã dùng bị loại khỏi luồng đề xuất mua. Lựa chọn có xác nhận socket CPU, DDR và socket tản nhiệt. Mỗi nhu cầu có thể bổ sung ngưỡng thông số tối thiểu.

Ba mục tiêu là giảm tổng giá, cân bằng giá với hiệu năng ước lượng và ưu tiên hiệu năng. Kết quả vẫn có trạng thái chưa xác nhận nếu thiếu BIOS, kích thước hoặc đầu cấp nguồn. Điểm nội bộ sử dụng lõi CPU, VRAM và dung lượng. Mục xem nâng cấp tìm phương án thay một nhóm linh kiện trong ngân sách nâng cấp.
