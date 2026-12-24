# Báo cáo kiểm thử PC Insight AI

Ngày kiểm tra 25/12/2026, nhánh `feature/audit-2`, trên Windows 11, Python 3.11, Node.js và MySQL 8.4, một máy tính. Dữ liệu gồm 10.580 linh kiện đang hiển thị và 12.249 tin bán. Mọi giá bán hiện tại được ghi nhận ngày 21/12/2026. Migration 0004.

## Cách chạy

| Nhóm | Lệnh | Cần có |
|---|---|---|
| Không cần mạng hay MySQL | `python -m pytest -m "not integration"` | Không |
| Phiên đăng nhập trên hai tab | `npm --prefix frontend test` | Không |
| API | `python -m pytest -m integration` | Website và MySQL đang chạy. Nếu website tắt, pytest ghi SKIPPED, không phải PASSED |
| Trình duyệt | `python tests/e2e/browser_check.py` | Website đang chạy, `requirements-e2e.txt`, Chromium hoặc Edge |
| Đánh giá gợi ý cấu hình | `python -m evaluation.builds`, `.ablation`, `.solver` | MySQL đang chạy |

Kiểm thử API và trình duyệt có ghi dữ liệu, nên đã được chạy trên một bản sao của cơ sở dữ liệu.

## Kết quả

| Nhóm | Số lượng | Đạt | Lỗi | Bỏ qua |
|---|---:|---:|---:|---:|
| Không cần mạng hay MySQL | 111 | 111 | 0 | 0 |
| Phiên đăng nhập trên hai tab | 4 | 4 | 0 | 0 |
| API trên bản sao | 5 | 5 | 0 | 0 |
| Trình duyệt, máy tính và điện thoại | 1 kịch bản, 5 lần | 3 lần | 2 lần | 0 |
| Build giao diện (`tsc`, `vite build`) | 1 | 1 | 0 | 0 |

Hai lần chạy trình duyệt đầu tiên bị lỗi 429, vì một phép kiểm tra khác chạy cùng lúc và cả hai vượt giới hạn 240 yêu cầu mỗi phút của API. Ba lần sau, khi chạy riêng, đều đạt. Vì vậy, hãy chạy kiểm thử trình duyệt và API cách nhau một phút.

| Chức năng | Cách kiểm tra | Kết quả |
|---|---|---|
| Đọc và làm sạch dữ liệu, gộp sản phẩm | Kiểm thử tự động với dòng dữ liệu thật và cửa hàng giả lập | Đạt |
| Quy tắc tương thích, công suất, tản nhiệt | Kiểm thử tự động | Đạt |
| Bộ tối ưu tìm đúng cấu hình tốt nhất | So với cách thử mọi tổ hợp trên cửa hàng 13 linh kiện | Đạt |
| Tìm kiếm, bộ lọc, chi tiết sản phẩm, PC Builder, gợi ý | Trình duyệt | Đạt |
| Tài khoản, lưu và chia sẻ cấu hình, theo dõi, cảnh báo | API | Đạt |
| Quyền truy cập trang quản trị | Mọi đường dẫn quản trị: 401 khi chưa đăng nhập, 403 với người dùng thường | Đạt |
| Ước lượng giá | Kiểm thử tự động, xem trên trình duyệt | Đạt |

## Đánh giá gợi ý cấu hình

Phép đo chính gồm 20 yêu cầu: ngân sách 15, 20, 30, 40 và 60 triệu với bốn nhu cầu.

| Chỉ số | Kết quả |
|---|---:|
| Số cấu hình | 60 |
| Vượt ngân sách, tính theo giá đã lưu | 0 |
| Có xung đột hoặc thiếu công suất nguồn | 0 |
| Được xác nhận đủ mọi quy tắc | 37 |
| Thời gian phản hồi, trung vị và dài nhất | 2,46 giây và 3,53 giây |

Ở ngân sách 6–12 triệu, 4 trong 24 yêu cầu không có cấu hình nào.

Tỷ lệ cấu hình được xác nhận, với 11 nhu cầu:

| Ngân sách | Được xác nhận |
|---|---:|
| 6–12 triệu | 3/171 (2%) |
| 15–20 triệu | 13/66 (20%) |
| 25–30 triệu | 33/66 (50%) |
| 40–60 triệu | 44/66 (67%) |
| 100 triệu | 29/33 (88%) |

"Được xác nhận" nghĩa là mọi quy tắc đều có đủ thông số. Linh kiện rẻ thường thiếu thông số trên trang bán. Các cấu hình còn lại không có xung đột đã biết, nhưng cần kiểm tra các mục được liệt kê.

| Cách chọn, cùng ứng viên và ràng buộc | Tìm được | Điểm so với tối ưu |
|---|---:|---:|
| CP-SAT | 20/20, đều tối ưu | 0% |
| Tham lam, tối đa 20.000 bước | 16/20 | -8,6% |
| Ngẫu nhiên, tốt nhất trong 5.000 lần | - | -24,6% |

Điểm của cách tham lam chỉ tính trên 16 yêu cầu tìm được cấu hình. Với cách ngẫu nhiên, lần chạy không tìm được cấu hình hợp lệ được tính 0 điểm.

| Cơ chế bị tắt | Cấu hình trả về | Được xác nhận | Ảnh hưởng |
|---|---:|---:|---|
| Không tắt | 60 | 37 | |
| Các cặp xung đột | 0 | 0 | Cả 60 cấu hình bị loại vì xung đột |
| Ràng buộc công suất | 10 | 7 | 50 cấu hình thiếu công suất nguồn |
| Ứng viên không bị lấn át | 60 | 28 | Điểm giảm trung bình 5,7% |
| Điểm thưởng thông số rõ ràng | 60 | 8 | Điểm tăng trung bình 1,1% |
| Cân bằng CPU và GPU | 60 | 37 | 1 cấu hình chơi game mất cân bằng |
| Mức giá sàn của GPU | 60 | 37 | Không thấy ảnh hưởng |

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
- Giá CPU của Nguyễn Công PC là giá khi mua cả bộ PC. Tính theo giá CPU mua lẻ, 7 trong 60 cấu hình vượt ngân sách (đếm trước lần sửa cuối, chưa đếm lại). Website có ghi chú cạnh giá.
- Hai cấu hình có ổ mSATA không lắp được trên bo mạch đã chọn. Lỗi này đã được sửa, và hệ thống không còn đề xuất ổ mSATA.
- Một số thông số trên trang cửa hàng khác với trang của hãng, ví dụ chiều dài nguồn Cooler Master MWE Gold 850 V3 là 140 mm so với 160 mm. Sai khác này không ảnh hưởng đến cấu hình đã kiểm tra.
- Một số trang của Gigabyte, MSI, Zotac, AMD và ASRock không mở được, nên các linh kiện đó chỉ được đối chiếu với trang cửa hàng.

## Lỗi đã tìm thấy và sửa

| Lỗi | Kiểm thử giữ lại |
|---|---|
| Trang sản phẩm đã mất vẫn giữ giá cũ | Giá bị xóa khi trang không còn, được giữ khi lỗi mạng |
| Sai socket CPU, công suất nguồn, số khe RAM do đọc nhầm chữ trên trang | Bảng các dòng dữ liệu thật |
| Gợi ý nâng cấp có thể không lắp vừa | Bỏ linh kiện chưa rõ socket hoặc chuẩn RAM |
| Một linh kiện hết hàng làm cả cấu hình đã lưu không mở được | Mở lại được với nơi bán khác hoặc ghi không có giá |

## Chưa kiểm thử hoặc còn giới hạn

- Dự báo giá trên dữ liệu thật: cần 65 ngày liên tục. Dữ liệu có tối đa 62 ngày, phần lớn do bên thứ ba cung cấp và chưa kiểm chứng.
- Trợ lý AI với khóa OpenAI thật.
- Huấn luyện mô hình và chạy worker trong Docker.
- Firefox, Safari và nhiều người dùng cùng lúc.
- "0 xung đột" là theo quy tắc của dự án và thông số cửa hàng công bố. Danh sách CPU và phiên bản BIOS của từng bo mạch chưa được kiểm tra hết.
