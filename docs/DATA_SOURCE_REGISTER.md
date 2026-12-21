# Đăng ký nguồn dữ liệu

| Nguồn | Dữ liệu có sẵn trong repo | Tự động hóa thực tế |
|---|---|---|
| GearVN | `01_data_collection/gearvn/data/output/gearvn/` | Bật trong môi trường local, 6 URL mỗi batch để tra cứu giá |
| HACOM | `01_data_collection/HACOM/data/output/` | Tắt mặc định |
| Phong Vũ | `01_data_collection/phongvu/raw_data/` | Tắt mặc định |
| MemoryZone | `01_data_collection/memoryzone/data/` | Tắt mặc định |
| Nguyễn Công PC | `01_data_collection/nguyencongPC/data/output/` | Tắt mặc định |

Adapter lấy Product và Offer công khai từ JSON-LD trên các URL danh mục đã nhập, kiểm tra đúng máy chủ, robots.txt, giá VND, giới hạn tốc độ và ghi lỗi. Quản trị viên xác minh điều khoản truy cập, quyền sử dụng dữ liệu và ảnh của từng nguồn trước khi bật. Hệ thống giữ nguồn tắt khi quyền sử dụng chưa được xác minh. Mã nguồn MIT có thông tin trong [LICENSE](../LICENSE).

Kiểm tra ngày 02/12/2026 ghi nhận GearVN công bố giới hạn sử dụng làm tham chiếu và cấm sử dụng cho huấn luyện AI. Pipeline giữ snapshot của nguồn này cho tra cứu giá tại chỗ. Pipeline huấn luyện, dự báo và công cụ OpenAI bỏ qua các sản phẩm thuộc nguồn này. [GearVN](https://gearvn.com/robots.txt)

HACOM, Phong Vũ và MemoryZone giữ trạng thái tắt theo giới hạn sử dụng thương mại đã công bố. Nguyễn Công PC giữ trạng thái tắt trong lúc xác minh điều kiện sử dụng. [HACOM](https://hacom.vn/chinh-sach-quy-dinh-chung) · [Phong Vũ](https://phongvu.vn/cong-nghe/dieu-khoan-va-dieu-kien-giao-dich-tren-website-va-app/) · [MemoryZone](https://memoryzone.com.vn/dieu-khoan-mua-ban-hang-hoa)
