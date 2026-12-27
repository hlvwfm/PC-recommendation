# Ráp · Kế hoạch mở rộng trang chủ

Ngày khảo sát 27/12/2026 · Mốc ứng dụng 5d9c636 · Đề xuất để thẩm định trước khi triển khai

**Quyết định đề xuất.** Giữ câu hỏi chọn PC ở đầu trang. Phía dưới, giúp người chưa biết hỏi gì khám phá một quyết định mua cụ thể. Dùng nguồn quốc tế để hiểu phần cứng và ứng dụng. Dùng báo giá đúng thị trường để quyết định mua ở đâu. Thử nghiệm bằng tiếng Việt trước, với hai nhóm người dùng là sinh viên chơi game và người mới dựng video.

**Câu hỏi nghiên cứu cho đồ án.** So với trang chỉ có ô nhập, người chưa có cấu hình cụ thể có chọn được một phương án đúng ngân sách và giải thích được đánh đổi nhanh hơn khi có hướng dẫn theo nhu cầu không? Người đã biết mình muốn gì vẫn phải đi thẳng tới kết quả được.

## 1. Khoảng trống hiện tại

Kiểm kê [builds.json](../builds.json) và chạy [select](../app/engine.js) ở mốc trên. Đếm một bộ theo tập URL sắp xếp, một tin bán theo URL. Hai cửa hàng đăng cùng sản phẩm có thể tạo hai URL.

| Quan sát | Hệ quả |
| --- | --- |
| 105 dòng, 82 tập URL, 76 URL bán hàng tại 4 cửa hàng, gồm 16 URL GPU | Không suy ra độ phổ biến từ số lần thuật toán chọn một món. |
| Ngày ghi nhận từ 17–23/04/2026. 63/76 URL chưa rõ tồn kho, cả 105 dòng đều chứa ít nhất một món như vậy | Chỉ dùng để minh họa. Không đủ lịch sử để công bố giá giảm tuần này hoặc còn hàng. |
| 70/105 dòng chưa xác nhận tương thích | Khi chuyển từ nội dung sang kết quả phải giữ cảnh báo và ngày ghi nhận. |
| Gaming AAA, ưu tiên giá trị, không yêu cầu RAM, trần 15 và 20 triệu đều có lựa chọn đầu 14.998.000 ₫ | Một bài hữu ích có thể giải thích khi nào nên giữ tiền. Tại trần 20 triệu, lựa chọn thứ hai là 19.018.000 ₫. |

Bộ dữ liệu đầy đủ của đồ án cũ và bộ báo giá dùng trên giao diện là hai phạm vi khác nhau. Giữ dữ liệu gốc để tái lập thí nghiệm. Không đưa lịch sử mô phỏng vào nội dung thời sự.

## 2. Học từ các sản phẩm khác

| Nguồn đã xem | Mẫu thiết kế có thể học | Cách áp dụng cho Ráp |
| --- | --- | --- |
| [Logical Increments](https://www.logicalincrements.com/) | Chọn theo trò chơi, công việc hoặc tầm tiền | Ba điểm bắt đầu rõ ràng thay cho danh sách hàng chục thông số. |
| [BestValueGPU](https://bestvaluegpu.com/history/new-and-used-rtx-5080-price-history-and-specs/) | Đặt giá trong bối cảnh thị trường, mốc thời gian và tình trạng mới/cũ | Ghi rõ thị trường và lịch sử so sánh ngay trên thẻ. Chỉ mở biểu đồ khi có quan sát tương ứng. |
| [Puget Systems](https://www.pugetsystems.com/solutions/video-editing-workstations/adobe-premiere-pro/hardware-recommendations/) | Giải thích nhu cầu phần cứng theo phần mềm và loại tác vụ | Hỏi độ phân giải và loại footage khi tư vấn dựng phim. Chỉ áp dụng bộ lọc mà backend hiểu. |
| [Riot Games](https://playvalorant.com/en-us/specs/) | Tách yêu cầu phần cứng theo mục tiêu trải nghiệm | Giải thích mốc cấu hình nhà phát hành và điều kiện đo. Không biến chúng thành cam kết FPS cho máy ghép. |

## 3. Trang chủ đề xuất

Giữ ảnh PC, tiêu đề và ô nhập hiện tại. Trên desktop thu chiều cao phần đầu vừa đủ để lộ tiêu đề nội dung tiếp theo. Trên điện thoại ưu tiên ô nhập, một liên kết “Khám phá” và các khối xếp dọc. Giữ nguyên vị trí cuộn khi quay lại. Không tự chạy OpenCode, hiển thị báo giá cá nhân hoặc thay đổi ngân sách khi mở trang.

| Thứ tự | Nội dung và thao tác | Khi thiếu dữ liệu |
| --- | --- | --- |
| 1 · Bạn cần PC để làm gì? | Gõ yêu cầu hoặc chọn ví dụ như hiện tại. | Ví dụ hoạt động ngoại tuyến. |
| 2 · Có đáng chi thêm? | Một bài nổi bật, hai bài ngắn. Mỗi bài nêu câu hỏi, một đánh đổi, ngày dữ liệu và hành động “Thử với ngân sách của tôi”. | Dùng ví dụ từ snapshot có nhãn tháng. Ẩn con số nếu không đối chiếu được. |
| 3 · Nhịp phần cứng | Một số liệu có kỳ đo, đối tượng khảo sát, nhận xét và liên kết nguồn. Chọn “Thử RAM 16 GB” để điền sẵn yêu cầu. | Nếu hết hạn, chuyển sang hướng dẫn đọc thông số. |
| 4 · Tin ảnh hưởng đến bạn | Tối đa ba tin. Mỗi tin có ngày, nguồn, nhóm người bị ảnh hưởng, thay đổi thực tế và hành động phù hợp. | Ẩn mục khi không còn bài đạt chuẩn. |
| 5 · Giá tại Việt Nam | Khi đủ dữ liệu, đưa một biến động đáng chú ý lên ngay sau mục 2. Mở lịch sử từng cửa hàng và thời điểm kiểm tra. | Chưa bật trong phiên bản đầu. |

**Ranh giới hành động.** Nhấn một bài mở phần đọc ngắn. Nút dùng thử chỉ điền câu hỏi có thể sửa và đưa con trỏ về ô nhập. Người dùng chủ động xác nhận trước khi gửi. Các thẻ không gọi LLM ngầm. Có thể mở nguồn gốc mà không cần đăng nhập.

### Ba ví dụ biên tập cho lần thử đầu

- **“Có 20 triệu, dùng hết hay giữ lại 5 triệu?”** Dữ liệu mẫu tháng 4. Hai máy chênh 4.020.000 ₫. SSD thay đổi từ 256 lên 2.048 GB, riêng SSD góp 2.200.000 ₫. Hiển thị cả các thay đổi còn lại qua chức năng so sánh. Đừng gán toàn bộ tiền chênh cho ổ đĩa.
- **“16 GB còn phổ biến đến đâu?”** Khảo sát Steam tháng 11/2026 ghi nhận 41,39% máy tham gia có 16 GB. Đây là cơ cấu máy tham gia khảo sát tự nguyện, không phải thị phần Việt Nam hay khuyến nghị mua. Cho thử cùng một ngân sách với 16 và 32 GB. [Steam Hardware Survey](https://store.steampowered.com/hwsurvey/)
- **“Dựng video có nên dồn tiền vào GPU?”** Giải thích vì sao codec, RAM và bộ nhớ lưu trữ cũng cần xem xét. Cho thử nhu cầu dựng phim ở hai mức RAM. Ghi rõ các yếu tố chưa được công cụ tính đến. [Puget Systems](https://www.pugetsystems.com/solutions/video-editing-workstations/adobe-premiere-pro/hardware-recommendations/)

## 4. Nguồn thông tin và tiêu chuẩn xuất bản

| Lớp | Nguồn ưu tiên | Cách dùng và điều kiện |
| --- | --- | --- |
| Xu hướng sử dụng | [Steam Hardware Survey](https://store.steampowered.com/hwsurvey/) | Xem mỗi tháng. Ghi tháng, mẫu khảo sát, đơn vị và mức thay đổi theo điểm phần trăm. Một kỳ là ảnh chụp. Cần ít nhất hai kỳ cùng định nghĩa để nói về xu hướng. |
| Công bố mới | [AMD Gaming](https://newsroom.amd.com/category/gaming/) và [NVIDIA GeForce](https://www.nvidia.com/en-au/geforce/news/) | Kiểm tra hàng tuần. Phân biệt công bố, ngày bán, đánh giá độc lập và thời điểm bán tại Việt Nam. Giá ra mắt nước ngoài không phải báo giá địa phương. |
| Đánh giá độc lập | [Tom’s Hardware GPU Hierarchy](https://www.tomshardware.com/reviews/gpu-hierarchy,4388.html), [Puget Bench](https://www.pugetsystems.com/pugetbench/creators/premiere-pro/) | Dẫn tới phương pháp và phiên bản bài thử. Không trộn cấu hình thử, độ phân giải, thế hệ bộ test hay điểm nội bộ. |
| Tin Việt Nam | [VnExpress RSS · Khoa học công nghệ](https://vnexpress.net/rss) | Dùng để tìm tin. Đối chiếu với nguồn gốc và đánh giá tính liên quan. Trang RSS nêu phạm vi cá nhân và phi lợi nhuận cùng yêu cầu ghi nguồn. Kiểm tra lại trước khi tự động phân phối. |
| Giá Việt Nam | [Sổ đăng ký nguồn](DATA_SOURCE_REGISTER.md), báo giá CSV được cửa hàng cho phép, [issue 5](https://github.com/hlvwfm/PC-recommendation/issues/5) | Ưu tiên một nguồn có thể lặp lại và đối chiếu thủ công mẫu SKU. Tách quyền tham chiếu, ảnh, huấn luyện và gửi qua mô hình. |
| Thử nghiệm Mỹ | [Best Buy Products API](https://developer.bestbuy.com/apis) | Có trường giá, mô tả, ảnh và tình trạng hàng. Thử 10 mã GPU nếu có quyền truy cập và quyền hiển thị phù hợp. Kiểm tra độ phủ trước khi xây luồng thị trường thứ hai. |
| Hàng cũ sau này | [eBay Browse](https://developer.ebay.com/api-docs/buy/browse/basics/overview.html) và [điều kiện production](https://www.developer.ebay.com/api-docs/buy/buy-requirements.html) | Cần xác minh phê duyệt và hợp đồng. Tách giá rao, tình trạng và phí giao hàng. Hoãn tới khi có nhu cầu thực. |

Các nguồn trên đã được đối chiếu qua trang công khai. Chưa xác nhận tài khoản API, quyền tái sử dụng dữ liệu hàng loạt hoặc khả năng giao hàng. Giai đoạn đầu dùng đường dẫn và phần dẫn giải tự viết. Không sao chép ảnh, bảng benchmark hoặc bài báo nguyên văn.

**Bài nào được lên trang?** Người biên tập phải trả lời được “ai bị ảnh hưởng, quyết định nào thay đổi, bằng chứng ở đâu?”. Ghi ngày xuất bản và ngày kiểm tra riêng. Tin mới hết hạn sau 14 ngày, số liệu tháng sau 60 ngày và bài hướng dẫn được rà soát sau 90 ngày. Đây là ngưỡng thí điểm. Nếu nguồn bị rút hoặc nội dung bị đính chính, gỡ thẻ và cập nhật ghi chú. OpenCode có thể soạn bản nháp từ đầu vào được phép. Con người duyệt trước khi xuất bản.

## 5. Giá và mở rộng thị trường

- **Giá biến động theo tin bán.** Khóa quan sát gồm thị trường, tiền tệ, cửa hàng, mã biến thể, tình trạng mới/cũ và điều kiện bảo hành. Không so phiên bản 8 GB với 16 GB hoặc trộn giá sau voucher riêng.
- **Cổng thử nghiệm VN.** Lấy 10 biến thể có quyền theo dõi. Thu hằng ngày 14 ngày. So trung vị 7 ngày gần nhất với 7 ngày trước, chỉ dùng giá còn hàng, mỗi ngày một điểm, tối thiểu 5 ngày hợp lệ mỗi cửa sổ và quan sát mới nhất trong 48 giờ. Hiển thị số ngày, giá trị tuyệt đối và tỷ lệ. Khi chỉ có một cửa hàng, ghi tên cửa hàng thay cho nhãn thị trường. Mất dữ liệu thì ẩn biến động. Không nội suy ngược hoặc dùng giá mô phỏng.
- **Thị trường thứ hai.** Chỉ thử mục tham khảo GPU Mỹ độc lập sau khi ghép chính xác được ít nhất 8/10 mã đã chọn bằng mã hãng và dung lượng. Lưu nguyên USD, địa điểm, phí chưa tính và ngày. Không xếp giá Mỹ vào danh sách có thể mua ở VN. Cần đủ báo giá bản địa cho cả tám nhóm linh kiện mới mở tư vấn trọn bộ cho một quốc gia.
- **Lý do quay lại.** Khi lịch sử đạt chuẩn, cho ghim một linh kiện trên thiết bị và so với lần ghé trước. Hoãn tài khoản, thông báo và dự báo đến khi xác nhận người dùng thực sự quay lại.

## 6. Thứ tự thực hiện và điều kiện dừng

Ước lượng cho một người, chưa gồm thời gian xin quyền hoặc chờ tích lũy quan sát. Mỗi dòng là một checkpoint độc lập trên nhánh phát triển.

| Mốc | Công sức | Việc thực hiện | Điều kiện hoàn tất |
| --- | --- | --- | --- |
| A · Thử nội dung | 0,5–1 ngày | Viết 3 thẻ mẫu, 1 điểm tin đã xác minh, 1 số liệu tháng. Đưa bản phác thảo cho 5 bạn học. | Ít nhất 4/5 biết nên bấm đâu để bắt đầu. Ghi lại điều gây nhầm lẫn. |
| B · Khám phá | 1–2 ngày | Một tệp nội dung có kiểm tra schema, một module giao diện, dùng lại ô nhập. Không thêm DB, CMS hay dịch vụ nền. | Không gọi mô hình khi tải. Mở được bằng bàn phím, thử ở 390 và 1360 px. Trở về đúng chỗ. Không ghi đè câu đang gõ nếu chưa xác nhận. |
| C · Biên tập | 1 ngày | Kiểm tra nguồn, hạn dùng, tách tin hãng và đánh giá. Thử cập nhật thủ công trong hai tuần. | Trang vẫn hữu ích khi ngoại tuyến hoặc không có tin. Nếu cần hơn 30 phút mỗi tuần thì giảm số thẻ trước khi tự động hóa. |
| D · Giá thật | 2–4 ngày kỹ thuật và 14 ngày quan sát | Thực hiện thí điểm theo issue 5, ưu tiên biến thể đang xuất hiện trên trang. | Chỉ xuất bản dòng vượt cổng dữ liệu. Tạm dừng nếu thiếu quyền hoặc không đối chiếu được SKU. |
| E · Mở rộng | 1 ngày đánh giá khả thi | Thử ghép 10 SKU Mỹ và phỏng vấn nhu cầu theo dõi giá. | Chỉ mở mục quốc tế khi có quyền, đạt ngưỡng ghép và người thử hiểu đúng nguồn giá. |

**Kiểm tra tự động trước khi xem UI.** Mở rộng npm run check để chặn ID trùng, URL không an toàn, nguồn thiếu ngày, ví dụ sai tổng, sai tiền tệ, thẻ gắn nhãn giảm giá thiếu bằng chứng và hành động không khớp schema. Test loại thẻ hết hạn bằng đồng hồ giả, chênh lệch cửa sổ thiếu ngày và trường hợp mọi thẻ đều bị ẩn. Giữ trần 400 dòng mỗi file sản phẩm và 3.800 dòng tổng. Mục tiêu B–C thêm tối đa 500 dòng kể cả test, không thêm framework.

**Đánh giá hiệu quả.** Dùng cùng snapshot cho trang hiện tại và bản thử, đổi thứ tự giữa 5 người. Một nhiệm vụ chưa có kế hoạch mua và một nhiệm vụ có ngân sách sẵn. Ghi thời gian đến danh sách phù hợp, khả năng nói đúng một đánh đổi, số lần hiểu nhầm giá và nguồn dẫn tới hành động. Mục tiêu 4/5 chọn được và giải thích trong hai phút, không ai hiểu giá lưu trữ hoặc giá Mỹ là giá bán hiện tại ở VN. Nếu người đã biết mình cần gì chậm hơn 10 giây ở trung vị, thu gọn phần khám phá. Nếu chỉ có lượt đọc mà không có quyết định tốt hơn, ưu tiên hướng dẫn theo nhu cầu và dừng mở rộng mục tin.
