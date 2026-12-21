# Kiến trúc hệ thống

FastAPI phục vụ nghiệp vụ và truy cập MySQL bằng SQLAlchemy. Alembic quản lý lịch sử schema. Vite chuyển tiếp API local đến FastAPI. Scheduler APScheduler chạy trong tiến trình riêng. Pipeline giữ khóa MySQL trong lúc nhập và ghi giá. Inference đọc artifact đã huấn luyện cùng checksum từ registry. Trợ lý truy cập hệ thống qua danh sách hàm backend giới hạn.

```mermaid
flowchart LR
    Retail["CSV nhà bán lẻ và trang công khai đã xác minh"] --> Extract["Trích xuất dữ liệu"]
    Extract --> Bronze["Snapshot JSONL"]
    Extract --> Silver["Chuẩn hóa và kiểm chất lượng"]
    Silver --> Mysql[(MySQL 8)]
    Mysql --> Gold["Tổng hợp giá theo ngày"]
    Gold --> ML["Đánh giá và dự báo"]
    ML --> Registry["Registry và artifact"]
    Mysql --> API["FastAPI"]
    Registry --> API
    API --> Solver["CP-SAT và bộ quy tắc"]
    API --> AI["OpenAI qua tool calling"]
    API --> UI["React"]
    Worker["APScheduler"] --> Extract
```

Các sơ đồ luồng còn lại nằm trong [Sơ đồ nghiệp vụ](SYSTEM_DIAGRAMS.md).
