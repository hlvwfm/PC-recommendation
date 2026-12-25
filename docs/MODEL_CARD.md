# Thẻ mô hình

Hồi quy có mục đích cung cấp tham chiếu giá quan sát của sản phẩm từ thông số và thương hiệu. Ứng dụng suy luận bằng artifact được tạo bởi pipeline mới, kiểm tra vị trí và checksum. Tệp model cũ chỉ dùng đối chiếu tên và kỹ thuật.

Nguồn huấn luyện là giá thấp nhất của các tin chưa hết hàng, ghi nhận ngày 21/12/2026. Giá hết hàng chỉ dùng khi không có giá nào khác. Dữ liệu của GearVN và lịch sử giá của bên thứ ba không được dùng. Phiên bản hash tập dữ liệu, ngày chạy, thuật toán, đặc trưng, tiền xử lý, kích thước tập và metric nằm trong metadata. Báo cáo cho biết model được phép hoạt động dựa trên test so với baseline. Giá, dữ liệu thiếu và cấu hình nguồn thay đổi có thể giảm độ chính xác.

Dự báo theo thời gian báo nguồn dữ liệu và độ dài chuỗi. Dự báo demo mô tả chuỗi mô phỏng. Trên dữ liệu thật, phương pháp được chọn chung cho mọi sản phẩm ở từng kỳ. Hiện nay cả ba kỳ đều dùng cách giữ nguyên giá hiện tại, vì cách này có sai số thấp nhất. Dự báo không cho biết khi nào giá sẽ thay đổi. Sản phẩm cần ít nhất 14 ngày có giá.
