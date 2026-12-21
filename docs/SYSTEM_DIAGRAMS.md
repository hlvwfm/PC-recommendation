# Sơ đồ nghiệp vụ và triển khai

## Use case

```mermaid
flowchart LR
    U[Người dùng] --> D[Tra cứu linh kiện]
    U --> B[Kiểm tra và lưu cấu hình]
    U --> A[Đặt cảnh báo giá]
    U --> C[Hỏi trợ lý AI]
    M[Quản trị viên] --> P[Điều phối batch]
    M --> R[Quản lý phiên bản mô hình]
    M --> Q[Xét duyệt ánh xạ]
```

## Luồng dữ liệu mức 0

```mermaid
flowchart LR
    S[Nhà bán lẻ] --> P[PC Insight AI]
    U[Người dùng] <--> P
    A[Quản trị] <--> P
    P <--> L[OpenAI]
```

## Luồng dữ liệu mức 1

```mermaid
flowchart LR
    S[CSV hoặc JSON-LD] --> E[ETL]
    E --> D[(MySQL)]
    U[Trình duyệt] <--> API[API v1]
    API <--> D
    API <--> R[Quy tắc và bộ tối ưu]
    API <--> I[Suy luận]
```

## Luồng ETL

```mermaid
flowchart LR
    Q[Batch chờ] --> E[Trích xuất]
    E --> B[Snapshot]
    E --> T[Chuẩn hóa]
    T --> W[Quarantine]
    T --> L[Upsert và quan sát giá]
    L --> A[Tổng hợp và cảnh báo]
```

## Luồng học máy

```mermaid
flowchart LR
    A[(Dữ liệu chuẩn)] --> F[Đặc trưng]
    F --> S[Chia nhóm hoặc chia theo thời gian]
    S --> E[Huấn luyện và đánh giá]
    E --> V[Registry và artifact]
    V --> P[Suy luận]
```

## Đăng nhập

```mermaid
sequenceDiagram
    actor N as Người dùng
    participant A as FastAPI
    participant D as MySQL
    N->>A: Gửi email và mật khẩu
    A->>D: Đọc tài khoản
    A->>A: Xác minh Argon2
    A->>D: Lưu hash refresh token
    A-->>N: JWT và refresh token
```

## Thu thập dữ liệu

```mermaid
sequenceDiagram
    actor M as Quản trị
    participant A as API
    participant D as MySQL
    participant W as Worker
    M->>A: Xếp lịch batch
    A->>D: Ghi trạng thái chờ
    W->>D: Đọc việc và giữ khóa
    W->>W: Trích xuất và chuẩn hóa
    W->>D: Ghi giá và thống kê
    M->>A: Xem chi tiết batch
```

## Đề xuất cấu hình

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as API
    participant D as MySQL
    participant S as CP-SAT
    U->>A: Ngân sách và nhu cầu
    A->>D: Đọc thông số và giá
    A->>S: Ứng viên và ràng buộc
    S-->>A: Các phương án
    A-->>U: Giá và quy tắc cần xác minh
```

## Trợ lý AI

```mermaid
sequenceDiagram
    actor N as Người dùng
    participant A as FastAPI
    participant L as OpenAI
    participant T as Công cụ nghiệp vụ
    N->>A: Gửi câu hỏi
    A->>L: Nội dung và schema tool
    L-->>A: Tool call
    A->>T: Kiểm tra quyền và thực hiện
    T-->>A: Kết quả
    A->>L: Gửi kết quả tool
    L-->>A: Phản hồi streaming
    A-->>N: SSE văn bản và card
```

## Triển khai local

```mermaid
flowchart LR
    B[Trình duyệt] --> V[Vite 5173]
    V --> API[FastAPI 8000]
    API --> DB[(MySQL 3306)]
    W[Worker APScheduler] --> DB
    API --> O[OpenAI API khi đã cấu hình]
```
