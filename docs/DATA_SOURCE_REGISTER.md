# Đăng ký nguồn dữ liệu

| Nguồn | Dữ liệu có sẵn trong repo | Tin bán trong cơ sở dữ liệu | Giá đọc ngày 21/12/2026 |
|---|---|---:|---:|
| GearVN | `legacy/01_data_collection/gearvn/data/output/gearvn/` | 942 | 939 |
| HACOM | `legacy/01_data_collection/HACOM/data/output/` | 1.166 | 1.082 |
| Phong Vũ | `legacy/01_data_collection/phongvu/raw_data/` | 2.512 | 2.186 |
| MemoryZone | `legacy/01_data_collection/memoryzone/data/` | 2.690 | 2.477 |
| Nguyễn Công PC | `legacy/01_data_collection/nguyencongPC/data/output/` | 4.939 | 2.908 |
| Tổng | | 12.249 | 9.592 |

## Đợt thu thập ngày 21/12/2026

Ngày 21/12/2026, dự án đọc trang sản phẩm công khai của cả năm cửa hàng để cập nhật giá, chỉ phục vụ đồ án. Đợt này gồm cả các cửa hàng mà bản đăng ký trước ghi là tắt. Cơ sở dữ liệu thu được không đưa lên GitHub. Hiện cả năm nguồn đều tắt, và cả lịch chạy lẫn lệnh cập nhật toàn bộ đều bỏ qua nguồn đang tắt.

Bộ thu thập lấy Product và Offer từ JSON-LD trên các URL đã nhập, kiểm tra đúng máy chủ, robots.txt, giá VND, giới hạn tốc độ và ghi lỗi. Quản trị viên cần xem lại điều khoản truy cập, quyền dùng dữ liệu và ảnh của từng nguồn trước khi bật.

## Giới hạn sử dụng

- **GearVN:** kiểm tra ngày 02/12/2026 cho thấy robots.txt chỉ cho dùng làm tham chiếu và cấm dùng để huấn luyện AI. Phần huấn luyện, dự báo và công cụ OpenAI bỏ qua các sản phẩm của nguồn này. [robots.txt](https://gearvn.com/robots.txt)
- **HACOM, Phong Vũ, MemoryZone:** điều khoản đã công bố giới hạn việc dùng cho mục đích thương mại. [HACOM](https://hacom.vn/chinh-sach-quy-dinh-chung) · [Phong Vũ](https://phongvu.vn/cong-nghe/dieu-khoan-va-dieu-kien-giao-dich-tren-website-va-app/) · [MemoryZone](https://memoryzone.com.vn/dieu-khoan-mua-ban-hang-hoa)
- **Nguyễn Công PC:** chưa xác minh được điều kiện sử dụng. Giá CPU của cửa hàng này có thể là giá khi mua cả bộ PC, mua lẻ có thể cao hơn. Website ghi chú điều này cạnh giá.

## Lịch sử giá của bên thứ ba

Cơ sở dữ liệu có thêm 558.505 dòng lịch sử giá từ 21/10 đến 20/12/2026 do một người ngoài dự án cung cấp. Dự án không tự thu thập các dòng này và **chưa kiểm chứng được nguồn gốc**. Chúng chỉ dùng cho biểu đồ lịch sử và danh sách giá tăng, giảm, không dùng làm giá bán hiện tại hay để huấn luyện mô hình ước lượng giá. Website ghi nhãn "bên thứ ba cung cấp, chưa kiểm chứng" ở các biểu đồ và danh sách có dữ liệu này.

Mã nguồn gốc dùng giấy phép MIT, xem [LICENSE](../LICENSE).
