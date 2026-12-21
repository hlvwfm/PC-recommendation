# Báo cáo kiểm thử PC Insight AI

Ngày kiểm tra 02/12/2026 trên Windows, Python 3.11, Node.js 24 và MySQL 8.0.44.

| Kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Cài đặt Windows, Alembic và MySQL | PASS | Đã chạy `setup.bat`, `start.bat` và `stop.bat`. Migration 0003, website và Swagger trả HTTP 200. |
| Python unit và tích hợp | PASS | 15 bài test kiểm tra dữ liệu, JSON-LD VND, tính tương thích, API danh mục, chuỗi giá, đăng ký/đăng nhập, quyền quản trị, cấu hình, cập nhật token và chat. |
| Dữ liệu và batch | PASS | Batch đọc 13.819 dòng, 13.008 dòng hợp lệ và 811 dòng vào kiểm tra. Chạy lại cùng dữ liệu tạo 0 quan sát trùng. Quản trị viên đưa batch vào hàng chờ và worker đã hoàn tất. |
| Huấn luyện và dự báo | PASS | Đã chạy `ml.train`, tạo 7 phiên bản đánh giá và 257 chuỗi dự báo mô phỏng. |
| Notebook | PASS | Đã thực thi 10 trên 10 notebook có đầu ra. |
| Frontend production build | PASS | `tsc --noEmit` và `vite build` thành công. Vite còn báo kích thước một chunk lớn hơn mức cảnh báo mặc định. |
| Firefox và Safari | NOT_RUN | Chưa kiểm tra trình duyệt này. |
| Chromium desktop và mobile | PASS | Giao diện, tìm kiếm, thêm linh kiện, ca socket, trình hướng dẫn gợi ý và trạng thái trợ lý. [Desktop](../reports/evaluation/website-desktop.png) · [PC Builder](../reports/evaluation/website-builder.png) · [Mobile](../reports/evaluation/website-mobile.png) |
| Tool Calling/OpenAI SDK | PASS | Bộ đôi kiểm thử kiểm tra schema strict, quyền người dùng, SSE và chế độ thiếu cấu hình. |
| OpenAI kết nối thật | NOT_RUN | Môi trường chưa có `OPENAI_API_KEY` và `OPENAI_MODEL`. |
| Thu thập live từ GearVN | PASS | Hai batch, mỗi batch đọc 6 URL và ghi 6 quan sát thực. Batch `c013cbc5` chạy qua API quản trị và worker, hoàn tất 17:40 ngày 02/12/2026. [JSONL](../data/raw/gearvn/2026-12-02/c013cbc5551c41a396419c71a49e04f7.jsonl) · [Giá trên trang chủ](../reports/evaluation/live-prices.png) · [Chi tiết quản trị](../reports/evaluation/live-batch.png) |
| Dự báo dựa trên giá thực dài ngày | NOT_RUN | Snapshot gốc chưa có chuỗi liên tục đủ dài. |

Tái lập bằng `run_tests.bat --e2e` khi frontend và backend đang chạy, có `requirements-e2e.txt` và Chromium hoặc Edge.
