# Kịch bản trình diễn

Kịch bản này dùng cơ sở dữ liệu của đồ án ở chế độ live, với giá ghi nhận ngày 21/12/2026. Bản cài mới từ GitHub có giá khác, nên các số có thể khác.

## Tính năng chính

1. **Trang chủ.** Mở [trang chủ](http://127.0.0.1:5173/) và xem các giá vừa ghi nhận, ngày ghi nhận và liên kết đến cửa hàng. Biểu đồ có đoạn dữ liệu do bên thứ ba cung cấp và được ghi nhãn chưa kiểm chứng.
2. **Danh mục.** Tìm "card đồ họa rtx 4060", mở "Colorful IGame GeForce RTX 4060 Ultra White OC" và xem giá bán, giá ước lượng và sai số thường gặp. Sản phẩm có bán ở GearVN không có giá ước lượng, vì nguồn này không cho dùng dữ liệu để huấn luyện AI.
3. **Gợi ý cấu hình.** Chọn Gaming AAA và ngân sách 20 triệu. Kết quả gồm ba phương án, mỗi phương án có trạng thái tương thích, ngày ghi nhận giá và các mục cần kiểm tra.
4. **Cảnh báo socket.** Trong PC Builder, thêm CPU Intel Core Ultra 5 225 và bo mạch "Mainboard Gigabyte H610M H V2 DDR4". Website báo socket LGA1851 khác LGA1700.
5. **Nâng cấp.** Thêm một cấu hình vào PC Builder, chọn nhóm cần nâng cấp và nhập ngân sách.
6. **Tài khoản.** Đăng nhập, lưu cấu hình, mở lại từ trang tài khoản và tạo liên kết chia sẻ.

## Trang quản trị

1. Đăng nhập bằng `ADMIN_EMAIL` và `ADMIN_PASSWORD` trong `.env`, rồi mở **Quản trị**.
2. Tab **Dữ liệu & batch** có các lần thu thập ngày 21/12/2026. Bấm một ID để xem số trang đã đọc và lỗi.
3. Tab **Mô hình** có các phiên bản, sai số và biểu đồ.
4. Nút **Chạy batch** đang mờ vì cả năm cửa hàng đều tắt. Không cần chạy khi trình diễn. Muốn chạy, xem [Đăng ký nguồn dữ liệu](DATA_SOURCE_REGISTER.md) rồi bật một cửa hàng trong **Thiết lập**.

## Những phần chưa trình diễn được

- **Dự báo giá:** cần 65 ngày liên tục cho mỗi sản phẩm. Dữ liệu hiện có tối đa 62 ngày và phần lớn là của bên thứ ba, nên website ẩn liên kết đến trang dự báo.
- **Trợ lý AI:** đang tắt. Trang trợ lý ghi "Trợ lý AI chưa được cấu hình".
