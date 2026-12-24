# Thiết kế dữ liệu

MySQL 8 sử dụng InnoDB và utf8mb4. Số tiền lưu bằng BIGINT VND. Một thành phần có nhiều sản phẩm nhà bán lẻ, mỗi sản phẩm nhà bán lẻ có URL định danh và chuỗi quan sát. Giá thiếu lưu NULL. Chỉ mục lịch sử ưu tiên linh kiện, loại dữ liệu và thời điểm. Khóa duy nhất trên offer, thời điểm và cờ mô phỏng giúp chạy lại an toàn.

Thông số lưu theo khóa chuyên biệt của từng nhóm trong JSON và có cột provenance. Khi các cửa hàng ghi khác nhau, hệ thống giữ giá trị được nhiều nguồn ghi nhất và chỉ để trống khi số nguồn ngang nhau. Xóa mềm linh kiện bằng cờ active. Dữ liệu riêng tư như cấu hình, danh sách theo dõi, thông báo và chat gắn user ID, một số quan hệ dùng xóa liên đới khi xóa tài khoản.

Migration ban đầu tạo các bảng nghiệp vụ. Migration thứ hai bổ sung vai trò, sở thích, thương hiệu, bản ghi chờ kiểm tra, benchmark, quy tắc, lịch sử đề xuất, yêu thích, metric và chi tiết bước chạy. Migration 0003 lưu trạng thái đã sở hữu trong cấu hình. Migration 0004 gộp danh sách yêu thích vào danh sách theo dõi.
