# Tích hợp OpenAI

Cấu hình `OPENAI_API_KEY`, `OPENAI_MODEL` và `OPENAI_ENABLED` trong `.env` của backend rồi khởi động lại. Mô hình cần hỗ trợ streaming và function calling với Structured Outputs.

API giới hạn tool đầu vào bằng schema và kiểm tra bằng Pydantic. Danh sách tool chỉ cung cấp truy vấn nghiệp vụ như tìm linh kiện, lịch sử giá, kiểm tra tương thích, tính chi phí, tạo gợi ý và đọc cấu hình của phiên người dùng hiện tại. Tool trả dữ liệu có cấu trúc, các đoạn trả lời và card tương ứng truyền bằng SSE. React hiển thị Markdown với HTML thô bị bỏ qua.

Khi chưa cấu hình, trang trợ lý hiển thị trạng thái rõ ràng và cho truy cập trình đề xuất theo ngân sách.
