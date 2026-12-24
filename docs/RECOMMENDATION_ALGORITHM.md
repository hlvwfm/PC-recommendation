# Thuật toán đề xuất cấu hình

CP-SAT chọn một sản phẩm cho mỗi nhóm: CPU, mainboard, GPU, RAM, SSD, PSU, case và tản nhiệt. Mọi cấu hình đều có card đồ họa rời, kể cả nhu cầu văn phòng, nên cần từ khoảng 6 triệu đồng.

## Chọn ứng viên

Hệ thống bỏ phụ kiện, máy bộ, hàng đã dùng, hàng hết và sản phẩm thiếu thông số cốt lõi như socket hoặc chuẩn RAM. GPU có giá dưới 40% trung vị của cùng chip bị coi là giá sai. Mỗi nhu cầu có mức tối thiểu riêng về số nhân, VRAM, RAM và dung lượng SSD.

## Ràng buộc

- Tổng giá không vượt ngân sách.
- Không chọn cặp linh kiện mà quy tắc tương thích báo xung đột: socket, chuẩn RAM, kích thước, đầu cấp nguồn, cổng lưu trữ.
- Không chọn cặp CPU và chipset mà hãng không công bố hỗ trợ cho mọi mẫu bo mạch. Khi người dùng tự ghép, website ghi "Chưa xác nhận".
- Nguồn mới có công suất ít nhất 1,2 × (CPU + GPU) + 100 W. Đây là mức dư khi thiết kế, không phải số của hãng. Nguồn đã sở hữu chỉ cần đủ CPU + GPU + 100 W.
- Tản nhiệt mới phải hợp với công suất CPU.
- Khi chơi game hoặc phát trực tiếp, CPU phải đủ mạnh so với GPU.

## Ba phương án

| Phương án | Mức chi tối đa |
|---|---|
| Tối ưu chi phí | 60% ngân sách |
| Cân bằng | 80% ngân sách |
| Ưu tiên hiệu năng | 100% ngân sách |

Cả ba dùng chung một mục tiêu: điểm hiệu năng cao, cộng thêm cho linh kiện có thông số rõ ràng, thương hiệu ưu tiên và công suất thấp nếu người dùng chọn, trừ đi giá. Nếu không có cấu hình nào trong mức 60% hoặc 80%, hệ thống lấy cấu hình rẻ nhất còn lại trong ngân sách và nói rõ trong lời giải thích. Mỗi lần giải có giới hạn 1,5 giây.

Điểm hiệu năng lấy từ bảng tham chiếu CPU và GPU trong `recommendation/performance.py`, cộng với dung lượng RAM và ổ lưu trữ, có trọng số theo nhu cầu. Đây là điểm ước lượng.

## Kết quả

Trạng thái "Tương thích" nghĩa là mọi quy tắc đều có đủ thông số và không có xung đột. "Chưa xác nhận" nghĩa là không thấy xung đột nhưng cửa hàng thiếu một số thông số, thường gặp ở linh kiện rẻ. Người dùng cần xem các mục được liệt kê trước khi mua.

Mục nâng cấp tìm linh kiện mạnh hơn trong ngân sách nâng cấp và bỏ qua linh kiện chưa rõ socket hoặc chuẩn RAM.
