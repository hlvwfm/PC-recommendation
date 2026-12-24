# Bảo mật

Mật khẩu dùng Argon2. JWT truy cập có hạn 25 phút. Sau khi đăng xuất hoặc đổi mật khẩu, JWT đã cấp vẫn dùng được đến khi hết hạn, còn refresh token bị thu hồi ngay. Refresh token lưu dạng hash, thu hồi khi đăng xuất, đổi mật khẩu hoặc sử dụng luân chuyển. Các truy vấn riêng tư kiểm tra tài khoản đang đăng nhập. Endpoint quản trị kiểm tra vai trò. ORM truyền tham số cho truy vấn. Input và output tool được giới hạn bằng schema.

Cấu hình giữ trong `.env` đã được ignore. Dùng tài khoản MySQL ít quyền và TLS khi triển khai ngoài máy cá nhân. Hạn chế CORS theo nguồn local và giới hạn tần suất API cơ bản theo IP. Markdown bỏ HTML thô. AI chỉ có công cụ nghiệp vụ, quyền đọc cấu hình của tài khoản đang đăng nhập và trạng thái chưa cấu hình khi thiếu khóa. Nhật ký quản trị lưu loại thao tác và định danh đã xử lý.
