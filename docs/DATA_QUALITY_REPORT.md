# Báo cáo chất lượng dữ liệu

| Kiểm tra | Xử lý |
|---|---|
| Giá 0, liên hệ hoặc thiếu | Lưu trạng thái thiếu giá và ghi số lượng. |
| Lệch nhãn danh mục | Ưu tiên tên sản phẩm có tiền tố rõ ràng và đối chiếu CSV thông số. |
| Phụ kiện và máy hoàn chỉnh trong danh mục | Ghi loại lỗi vào staging và loại khỏi các đề xuất linh kiện. |
| Sai hoặc thiếu socket | Đối chiếu socket ghi nhận và chipset xác định. Thông số mâu thuẫn cần xác minh. |
| URL trùng và ảnh lỗi | Giữ định danh theo URL nhà bán lẻ. UI hiển thị biểu tượng nhóm khi ảnh thiếu. |
| Quan sát lặp | Khóa trên ID sản phẩm cửa hàng, thời điểm và cờ mô phỏng. |
| Cùng một sản phẩm ở nhiều cửa hàng | Tự động gộp khi trùng model hoặc mã của hãng và thông số không mâu thuẫn. Không gộp sản phẩm của GearVN. |
| Ánh xạ gần giống | Gợi ý theo model, SKU, tên và thuộc tính rồi chờ quản trị viên. Ngày 25/12/2026 có 53 gợi ý đang chờ. |
| Trang sản phẩm không còn | Xóa giá hiện tại và ghi hết hàng, giữ lịch sử giá. Lỗi mạng thì giữ nguyên giá. |

Lần nhập CSV gần nhất (25/12/2026) đọc 13.819 dòng, 12.812 dòng hợp lệ và 1.007 dòng bị loại, gồm phụ kiện, máy bộ, nhóm chưa hỗ trợ và vài dòng thiếu định danh.

Trang quản trị hiển thị số đã đọc, hợp lệ, lỗi, bản ghi mới, bản ghi cập nhật và ảnh chụp giá theo batch. Dữ liệu được lọc cho lựa chọn cấu hình có nguồn và thuộc tính đủ để xác minh các ràng buộc cốt lõi.
