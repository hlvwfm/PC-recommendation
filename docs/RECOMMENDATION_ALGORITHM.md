# Thuật toán đề xuất cấu hình

CP-SAT chọn một sản phẩm cho mỗi nhóm: CPU, mainboard, GPU, RAM, SSD, PSU, case và tản nhiệt. Với nhu cầu văn phòng, học tập và lập trình, cấu hình có thể không có card rời nếu CPU có đồ họa tích hợp. Hệ thống xét điều này theo tên mẫu CPU, vì thông số cửa hàng ghi có khi sai. Các nhu cầu khác luôn có card rời.

## Chọn ứng viên

Hệ thống bỏ phụ kiện, máy bộ, hàng đã dùng, hàng hết và sản phẩm thiếu thông số cốt lõi như socket hoặc chuẩn RAM. GPU có giá dưới 40% trung vị của cùng chip bị coi là giá sai. Giá CPU đã lưu của Nguyễn Công PC cũng không được dùng, vì đó là giá khi mua cả bộ PC, thấp hơn giá mua lẻ (`whole_pc_only` trong `backend/app/source_rights.py`). Trang sản phẩm vẫn hiện giá này kèm ghi chú. Mỗi nhu cầu có mức tối thiểu riêng về số nhân, VRAM, RAM và dung lượng SSD.

## Ràng buộc

- Tổng giá không vượt ngân sách.
- Không chọn cặp linh kiện mà quy tắc tương thích báo xung đột: socket, chuẩn RAM, kích thước, đầu cấp nguồn, cổng lưu trữ.
- Không chọn cặp CPU và chipset mà hãng không công bố hỗ trợ cho mọi mẫu bo mạch. Khi người dùng tự ghép, website ghi "Chưa xác nhận".
- Nguồn mới có công suất ít nhất 1,2 × (CPU + GPU) + 100 W. Đây là mức dư khi thiết kế, không phải số của hãng. Nguồn đã sở hữu chỉ cần đủ CPU + GPU + 100 W.
- Nguồn mới cũng phải đạt mức mà trang sản phẩm card thường đề nghị. Mức này là trung vị theo chip từ 1.110 dòng thông số của bốn cửa hàng, trong `recommendation/power.py`.
- Tản nhiệt mới phải hợp với công suất CPU và có socket được xác nhận. Tản nhiệt hỗ trợ LGA1700 cũng dùng được cho LGA1851, vì hai socket có cùng vị trí lỗ bắt.
- Khi chơi game hoặc phát trực tiếp, CPU phải đủ mạnh so với GPU.
- Nếu người mua chọn tối đa 2 hoặc 3 cửa hàng, mỗi giá bán là một lựa chọn riêng và số cửa hàng được dùng không vượt giới hạn.

## Ba phương án

| Phương án | Mức chi tối đa |
|---|---|
| Tối ưu chi phí | 60% ngân sách |
| Cân bằng | 80% ngân sách |
| Ưu tiên hiệu năng | 100% ngân sách |

Cả ba dùng chung một mục tiêu: điểm hiệu năng cao, cộng thêm cho linh kiện có thông số rõ ràng, thương hiệu ưu tiên và công suất thấp nếu người dùng chọn, trừ đi giá. Nếu không có cấu hình nào trong mức 60% hoặc 80%, hệ thống lấy cấu hình rẻ nhất còn lại trong ngân sách và nói rõ trong lời giải thích. Mỗi lần giải có giới hạn 1,5 giây.

Điểm hiệu năng lấy từ bảng tham chiếu CPU và GPU trong `recommendation/performance.py`, cộng với dung lượng RAM và ổ lưu trữ, có trọng số theo nhu cầu. Đây là điểm ước lượng.

## Giới hạn số cửa hàng

Kết quả trên 20 yêu cầu, so với không giới hạn (`reports/evaluation/shops.json`):

| Giới hạn | Tìm được | Được xác nhận | Điểm hiệu năng | Giá |
|---|---:|---:|---:|---:|
| Không giới hạn | 20/20 | 12 | | |
| Tối đa 3 cửa hàng | 20/20 | 12 | -0,6% | +0,6% |
| Tối đa 2 cửa hàng | 20/20 | 1 | -3,1% | +3,0% |
| Chỉ món còn hàng | 20/20 | 4 | -9,6% | +7,3% |

Với 2 cửa hàng, ít cấu hình được xác nhận đủ hơn hẳn, nên website ghi chú điều này ngay tại lựa chọn.

## Kết quả

Trạng thái "Tương thích" nghĩa là mọi quy tắc đều có đủ thông số và không có xung đột. "Chưa xác nhận" nghĩa là không thấy xung đột nhưng cửa hàng thiếu một số thông số, thường gặp ở linh kiện rẻ. Người dùng cần xem các mục được liệt kê trước khi mua.

Khi một món hết hàng, hệ thống giữ nguyên các món khác và thử mọi linh kiện cùng nhóm với đúng các ràng buộc ở trên. Món không làm tăng số mục chưa xác nhận được xếp trước, sau đó đến món có điểm hiệu năng gần nhất, rồi giá gần nhất.

Mục nâng cấp tìm linh kiện mạnh hơn trong ngân sách nâng cấp và bỏ qua linh kiện chưa rõ socket hoặc chuẩn RAM. Nguồn được gợi ý phải đạt mức đề nghị của card. Khi card mới cần nguồn lớn hơn nguồn đang có, website ghi chú ngay tại gợi ý.
