# Báo cáo kiểm thử PC Insight AI

Ngày kiểm tra 25/12/2026, nhánh `feature/buyable-builds`, trên Windows 11, Python 3.11, Node.js và MySQL 8.4, một máy tính. Dữ liệu gồm 10.580 linh kiện đang hiển thị và 12.249 tin bán. Mọi giá bán hiện tại được ghi nhận ngày 21/12/2026. Migration 0004.

## Cách chạy

| Nhóm | Lệnh | Cần có |
|---|---|---|
| Không cần mạng hay MySQL | `python -m pytest -m "not integration"` | Không |
| Phiên đăng nhập trên hai tab | `npm --prefix frontend test` | Không |
| API | `python -m pytest -m integration` | Website và MySQL đang chạy. Nếu website tắt, pytest ghi SKIPPED, không phải PASSED |
| Trình duyệt | `python tests/e2e/browser_check.py` | Website đang chạy, `requirements-e2e.txt`, Chromium hoặc Edge |
| Đánh giá gợi ý cấu hình và dự báo | `python -m evaluation.builds`, `.ablation`, `.solver`, `.shops`, `.forecast` | MySQL đang chạy |

Kiểm thử API và trình duyệt có ghi dữ liệu, nên đã được chạy trên một bản sao của cơ sở dữ liệu.

## Mục tiêu và kết quả đo

| Mục tiêu | Kết quả | Tệp |
|---|---|---|
| Không vượt ngân sách | 0/60 cấu hình vượt, theo giá đã lưu | `builds.json` |
| Không dùng giá CPU chỉ dành cho bộ PC | 0/60 cấu hình dùng giá đó | `builds.json` |
| Không có xung đột theo quy tắc của dự án | 0/60 | `builds.json` |
| Đủ thông số để xác nhận mọi quy tắc | 40/60 | `builds.json` |
| Bộ giải tìm được phương án tối ưu | 20/20 yêu cầu | `solver.json` |
| Mua ở tối đa 3 cửa hàng | 20/20 yêu cầu, điểm giảm trung bình 0,6% | `shops.json` |
| Trả lời trong vài giây | Dài nhất 1,61 giây khi có một người dùng, 5,78 giây khi có năm người dùng cùng lúc | `builds_time.json` |
| Dự báo giá có sai số đo được | Sai số trung bình 25.908 đồng sau 7 ngày và 70.238 đồng sau 30 ngày | `forecast.json` |
| Gộp đúng sản phẩm giữa các cửa hàng | 198/200 cặp ngẫu nhiên (99%, khoảng tin cậy 95%: 96,4–99,7%) | |
| Kết luận "Tương thích" đúng với thông số bên ngoài | 10/10 cặp (khoảng tin cậy 95%: 72,2–100%) | |
| Kết luận "Không tương thích" đúng với thông số bên ngoài | 14/19 cặp (khoảng tin cậy 95%: 51,2–88,2%) | |
| So với chatbot | Chưa đo | |

## Kết quả

| Nhóm | Số lượng | Đạt | Lỗi | Bỏ qua |
|---|---:|---:|---:|---:|
| Không cần mạng hay MySQL | 154 | 154 | 0 | 0 |
| Phiên đăng nhập trên hai tab | 4 | 4 | 0 | 0 |
| API trên bản sao | 6 | 6 | 0 | 0 |
| Trình duyệt, máy tính và điện thoại | 1 kịch bản, 8 lần | 4 lần | 4 lần | 0 |
| Build giao diện (`tsc`, `vite build`) | 1 | 1 | 0 | 0 |

Hai lần chạy trình duyệt đầu tiên dừng ở PC Builder: kịch bản còn đòi card rời với CPU có đồ họa tích hợp, và bộ đếm nhóm linh kiện đếm dư một nhóm. Kịch bản và bộ đếm đã được sửa. Lần thứ ba dừng vì kịch bản chọn một sản phẩm chỉ bán ở GearVN, vốn không được dự báo. Lần thứ tư đạt toàn bộ, và lần thứ năm, sau khi sửa quy tắc tản nhiệt, cũng đạt. Lần thứ sáu dừng vì bước mới về món thay thế tìm sai nhãn trên trang. Sau khi sửa kịch bản, lần thứ bảy đạt. Lần thứ tám, có thêm lựa chọn chỉ mua món còn hàng, cũng đạt. API giới hạn 240 yêu cầu mỗi phút, nên hãy chạy kiểm thử trình duyệt và API cách nhau một phút.

| Chức năng | Cách kiểm tra | Kết quả |
|---|---|---|
| Đọc và làm sạch dữ liệu, gộp sản phẩm | Kiểm thử tự động với dòng dữ liệu thật và cửa hàng giả lập | Đạt |
| Quy tắc tương thích, công suất, tản nhiệt | Kiểm thử tự động | Đạt |
| Bộ tối ưu tìm đúng cấu hình tốt nhất | So với cách thử mọi tổ hợp trên một cửa hàng giả lập nhỏ | Đạt |
| Tìm món thay thế khi hết hàng | So với cách thử mọi linh kiện trên cửa hàng giả lập, API và trình duyệt | Đạt |
| Giới hạn số cửa hàng | So với cách giải riêng từng cặp cửa hàng | Đạt |
| Máy không có card rời, giá chỉ dành cho bộ PC, mức nguồn đề nghị | Kiểm thử tự động, API và trình duyệt | Đạt |
| Dự báo giá | Kiểm thử tự động, API và trình duyệt | Đạt |
| Tìm kiếm, bộ lọc, chi tiết sản phẩm, PC Builder, gợi ý | Trình duyệt | Đạt |
| Tài khoản, lưu và chia sẻ cấu hình, theo dõi, cảnh báo | API | Đạt |
| Quyền truy cập trang quản trị | Mọi đường dẫn quản trị: 401 khi chưa đăng nhập, 403 với người dùng thường | Đạt |
| Ước lượng giá | Kiểm thử tự động, xem trên trình duyệt | Đạt |

## Kiểm tra việc gộp sản phẩm

Từ các sản phẩm có ở nhiều cửa hàng, 200 cặp được chọn ngẫu nhiên. Tên và mã sản phẩm của từng cặp được so sánh với sự hỗ trợ của công cụ AI. Sáu cặp chưa rõ được xem lại trên trang cửa hàng hoặc trong thông số đã lưu. Kết quả là 198 cặp cùng sản phẩm. Hai cặp không chắc chắn được tính là sai: Ryzen 3 3200G khác kiểu đóng gói và RAM Kingston khác đuôi mã.

Trong 39 cặp có tên gần giống mà hệ thống không gộp, 20 cặp đúng là khác nhau và 19 cặp có vẻ cùng sản phẩm. Hệ thống ưu tiên không gộp nhầm, nên còn bỏ sót một số sản phẩm trùng.

## Đối chiếu quy tắc tương thích với nguồn bên ngoài

30 cặp linh kiện được chọn ngẫu nhiên theo từng quy tắc: 10 cặp hệ thống báo tương thích và 20 cặp báo không tương thích. Công cụ AI tra thông số của hãng mà không biết câu trả lời của hệ thống. Khi không mở được trang của hãng thì dùng trang cửa hàng khác hoặc bài đánh giá. Các cặp có kết quả khác nhau được xem lại.

- Cả 10 cặp báo tương thích đều đúng. Trong số này, cặp vỏ NZXT H7 với nguồn Corsair RM750E chỉ có số liệu của một mẫu vỏ cùng dòng.
- Trong 20 cặp báo không tương thích, 14 cặp đúng, 5 cặp thật ra lắp được, và 1 cặp phụ thuộc cách lắp: vỏ Thermaltake The Tower 500 chỉ vừa card 330 mm khi tháo nắp che nguồn.
- Nguyên nhân của 5 cặp sai là cửa hàng ghi thiếu hoặc ghi thấp thông số: danh sách socket của hai tản nhiệt, số đầu cấp nguồn, vị trí lắp radiator và dung lượng RAM tối đa.

Như vậy hệ thống thiên về thận trọng: trong mẫu này không có cặp nào bị báo nhầm là lắp được, nhưng một số linh kiện lắp được bị loại. Mẫu nhỏ nên khoảng tin cậy còn rộng.

Sau lần đo này, quy tắc socket tản nhiệt được sửa hai điểm. Các số ở trên là kết quả trước khi sửa, và chưa có mẫu mới để đo lại.

- Tản nhiệt hỗ trợ LGA1700 được coi là lắp được với LGA1851, vì Intel và Noctua cho biết hai socket có cùng vị trí lỗ bắt. Số tản nhiệt được báo hợp với LGA1851 tăng từ 83 lên 253 trong 370 mẫu.
- Khi cửa hàng chỉ ghi socket của Intel hoặc chỉ ghi socket AM của AMD, website báo "Chưa xác nhận" cho CPU của hãng còn lại. Bộ gợi ý không chọn các cặp này.

## Đánh giá gợi ý cấu hình

Phép đo chính gồm 20 yêu cầu: ngân sách 15, 20, 30, 40 và 60 triệu với bốn nhu cầu.

| Chỉ số | Kết quả |
|---|---:|
| Số cấu hình | 60 |
| Vượt ngân sách, tính theo giá đã lưu | 0 |
| Có xung đột hoặc thiếu công suất nguồn | 0 |
| Được xác nhận đủ mọi quy tắc | 40 |
| Không có card rời, dùng đồ họa của CPU | 15, đều được xác nhận |
| Có nguồn thấp hơn mức đề nghị của card | 0 |
| Dùng giá CPU chỉ dành cho bộ PC | 0 |
| Thời gian phản hồi, trung vị và dài nhất | 1,23 giây và 1,61 giây |

Cấu hình không có card rời có ít quy tắc cần kiểm tra hơn. Trong 45 cấu hình có card rời, 25 được xác nhận.

Ở ngân sách 6–12 triệu, 7 trong 24 yêu cầu không có cấu hình nào: Gaming eSports 6 triệu, Gaming AAA 6 đến 7 triệu, AI và Machine Learning 6 đến 9 triệu. Trước khi bỏ giá CPU chỉ dành cho bộ PC, con số này là 4.

Tỷ lệ cấu hình được xác nhận, với 11 nhu cầu:

| Ngân sách | Được xác nhận |
|---|---:|
| 6–12 triệu | 28/148 (19%) |
| 15–20 triệu | 21/66 (32%) |
| 25–30 triệu | 37/66 (56%) |
| 40–60 triệu | 45/66 (68%) |
| 100 triệu | 29/33 (88%) |

"Được xác nhận" nghĩa là mọi quy tắc đều có đủ thông số. Linh kiện rẻ thường thiếu thông số trên trang bán. Các cấu hình còn lại không có xung đột đã biết, nhưng cần kiểm tra các mục được liệt kê.

| Cách chọn, cùng ứng viên và ràng buộc | Tìm được | Điểm so với tối ưu |
|---|---:|---:|
| CP-SAT | 20/20, đều tối ưu | 0% |
| Tham lam, tối đa 20.000 bước | 13/20 | -9,1% |
| Ngẫu nhiên, tốt nhất trong 5.000 lần | - | -24,9% |

Điểm của cách tham lam chỉ tính trên 13 yêu cầu tìm được cấu hình. Với cách ngẫu nhiên, lần chạy không tìm được cấu hình hợp lệ được tính 0 điểm.

| Cơ chế bị tắt | Cấu hình trả về | Được xác nhận | Ảnh hưởng |
|---|---:|---:|---|
| Không tắt | 60 | 40 | |
| Các cặp xung đột | 4 | 1 | 56 cấu hình bị loại vì xung đột |
| Ràng buộc công suất | 23 | 19 | 37 cấu hình thiếu công suất nguồn |
| Ứng viên không bị lấn át | 60 | 23 | Điểm giảm trung bình 5,9% |
| Điểm thưởng thông số rõ ràng | 60 | 9 | Điểm tăng trung bình 1,0% |
| Cân bằng CPU và GPU | 60 | 40 | Không thấy ảnh hưởng |
| Mức giá sàn của GPU | 60 | 40 | Không thấy ảnh hưởng |

## Món thay thế khi hết hàng

Phép đo thử thay từng linh kiện trong 60 cấu hình chính, tổng cộng 465 linh kiện.

| Chỉ số | Kết quả |
|---|---:|
| Có cửa hàng thứ hai bán đúng linh kiện đó | 89/465 (19%) |
| Tìm được món khác vừa cấu hình và ngân sách | 447/465 (96%) |
| Phương án thay thế vượt ngân sách | 0 |
| Thời gian tìm, trung vị và dài nhất | 0,81 giây và 1,07 giây |

Món thay thế đầu tiên giữ nguyên điểm hiệu năng ở 381 trường hợp và thường đắt hơn khoảng 15%. Các trường hợp được xem trong số 18 lần không tìm được là cấu hình gần như đã dùng hết ngân sách.

## Tồn kho của các món được gợi ý

Trong 465 linh kiện của 60 cấu hình chính, 303 linh kiện (65%) chưa rõ tồn kho, đều ở HACOM và Nguyễn Công PC. Giá quá rẻ có thể là tin cũ của món không còn bán. Vì vậy website ghi tình trạng hàng cạnh từng cửa hàng và có lựa chọn "Chỉ chọn món còn hàng", mặc định tắt.

Khi bật lựa chọn này, cả 20 yêu cầu vẫn có cấu hình. Điểm của cấu hình đầu tiên giảm trung bình 9,6%, nhiều nhất 47,4%, và giá tăng 7,3%. Số cấu hình đầu tiên được xác nhận đủ giảm từ 12 xuống 4 (`shops.json`). "Còn hàng" là tình trạng vào ngày ghi nhận giá, không phải hôm nay.

## Dự báo giá

Dữ liệu gồm giá theo ngày của 7.516 sản phẩm từ 21/10 đến 21/12/2026. 78% sản phẩm không đổi giá lần nào. Các ngày đầu dùng để chọn phương pháp, tối đa bảy ngày cuối dùng để đo. Bảng ghi sai số tuyệt đối trung bình (đồng) trên các ngày cuối:

| Phương pháp | 7 ngày | 14 ngày | 30 ngày |
|---|---:|---:|---:|
| Giữ nguyên giá hiện tại (được chọn) | 25.908 | 39.926 | 70.238 |
| Trung bình 7 ngày | 32.166 | 45.166 | 72.507 |
| Holt giảm dần | 33.071 | 48.518 | 81.030 |
| Giá cùng thứ các tuần trước | 52.759 | 64.796 | 102.883 |
| LightGBM (chỉ để so sánh) | 25.056 | 39.901 | Chưa đủ ngày |

Với các sản phẩm từng đổi giá, cách giữ nguyên giá có sai số 77.794, 108.046 và 172.844 đồng. Sai số thấp chủ yếu vì phần lớn giá không đổi. Dự báo không cho biết khi nào giá sẽ thay đổi.

## Mô hình ước lượng giá

Sai số tuyệt đối trung bình (triệu đồng) trên 20 lần chia dữ liệu theo nhóm sản phẩm:

| Nhóm | Mô hình | Sai số, ± độ lệch chuẩn | Trung vị chung | Bảng trung vị theo thông số chính |
|---|---|---:|---:|---:|
| CPU | CatBoost | 7,78 ± 3,54 | 16,67 | 10,15 |
| GPU | Random Forest | 9,31 ± 4,93 | 20,92 | 13,04 |
| RAM | XGBoost | 3,18 ± 0,78 | 6,85 | **3,04** |
| SSD | XGBoost | 2,47 ± 0,60 | 4,21 | 2,54 |

Với RAM, bảng trung vị đơn giản theo dung lượng và chuẩn DDR tốt hơn mô hình. Riêng RAM đang bán, sai số là 2,95 so với 3,90 triệu đồng. Website vẫn dùng mô hình và ghi rõ sai số.

## Năm cấu hình được kiểm tra bằng tay

Ngày 25/12/2026, trang cửa hàng của năm cấu hình (6, 15, 20, 40 và 60 triệu) được mở lại, cùng trang của hãng khi truy cập được.

- Giá của 26 linh kiện không phải CPU đều đúng với giá đã lưu.
- Giá CPU của Nguyễn Công PC là giá khi mua cả bộ PC. Sau lần kiểm tra này, hệ thống không còn dùng giá đó để gợi ý, và website có ghi chú cạnh giá. Năm cấu hình trên được tạo trước thay đổi này.
- Hai cấu hình có ổ mSATA không lắp được trên bo mạch đã chọn. Lỗi này đã được sửa, và hệ thống không còn đề xuất ổ mSATA.
- Một số thông số trên trang cửa hàng khác với trang của hãng, ví dụ chiều dài nguồn Cooler Master MWE Gold 850 V3 là 140 mm so với 160 mm. Sai khác này không ảnh hưởng đến cấu hình đã kiểm tra.
- Một số trang của Gigabyte, MSI, Zotac, AMD và ASRock không mở được, nên các linh kiện đó chỉ được đối chiếu với trang cửa hàng.

## Lỗi đã tìm thấy và sửa

| Lỗi | Kiểm thử giữ lại |
|---|---|
| Trang sản phẩm đã mất vẫn giữ giá cũ | Giá bị xóa khi trang không còn, được giữ khi lỗi mạng |
| Sai socket CPU, công suất nguồn, số khe RAM do đọc nhầm chữ trên trang | Bảng các dòng dữ liệu thật |
| Gợi ý nâng cấp có thể không lắp vừa | Bỏ linh kiện chưa rõ socket hoặc chuẩn RAM |
| Gợi ý nâng cấp nguồn thấp hơn mức đề nghị của card | Nguồn mới phải đạt mức đề nghị |
| Một linh kiện hết hàng làm cả cấu hình đã lưu không mở được | Mở lại được với nơi bán khác hoặc ghi không có giá |

## Chưa kiểm thử hoặc còn giới hạn

- Dự báo giá dựa trên 62 ngày, nên chưa đánh giá được thay đổi theo mùa hoặc dịp khuyến mãi lớn.
- Trợ lý AI với khóa OpenAI thật.
- Huấn luyện mô hình và chạy worker trong Docker.
- Firefox và Safari.
- Nhiều hơn mười người dùng cùng lúc. Khi năm người cùng xin gợi ý, thời gian chờ trung vị là 4,9 giây và dài nhất là 5,8 giây.
- "0 xung đột" là theo quy tắc của dự án và thông số cửa hàng công bố. Danh sách CPU và phiên bản BIOS của từng bo mạch chưa được kiểm tra hết.
