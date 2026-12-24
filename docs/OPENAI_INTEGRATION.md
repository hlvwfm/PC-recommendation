# Tích hợp OpenAI

Cấu hình `OPENAI_API_KEY`, `OPENAI_MODEL` và `OPENAI_ENABLED` trong `.env` của backend rồi khởi động lại. Mô hình cần hỗ trợ streaming và function calling với Structured Outputs.

API giới hạn tool đầu vào bằng schema và kiểm tra bằng Pydantic. Danh sách tool chỉ cung cấp truy vấn nghiệp vụ như tìm linh kiện, lịch sử giá, kiểm tra tương thích, tính chi phí, tạo gợi ý và đọc cấu hình của phiên người dùng hiện tại. Tool trả dữ liệu có cấu trúc, các đoạn trả lời và card tương ứng truyền bằng SSE. React hiển thị Markdown với HTML thô bị bỏ qua.

Khi thiếu khóa hoặc `OPENAI_ENABLED=false`, trang trợ lý ghi rõ là chưa được cấu hình và dẫn đến trang gợi ý theo ngân sách. Khi khóa bị OpenAI từ chối, người dùng chỉ thấy thông báo chung là chưa nhận được phản hồi, còn loại lỗi nằm trong nhật ký máy chủ. Trong đồ án, trợ lý đang tắt và chưa được kiểm thử với khóa thật.
