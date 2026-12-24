# Phần cũ của dự án

Thư mục này giữ mã, notebook, dữ liệu và mô hình của phiên bản gốc (xem `LICENSE` và `THIRD_PARTY_NOTICES.md`). Website hiện tại không chạy mã nào ở đây.

| Thư mục | Nội dung | Còn được dùng? |
|---|---|---|
| `01_data_collection` | Mã thu thập và dữ liệu thô của năm cửa hàng | **Có**, các tệp CSV khai báo trong `SOURCES` (`pipeline/normalization.py`) |
| `02_data_processing` | Notebook làm sạch dữ liệu | Không |
| `03_data_train` | Dữ liệu huấn luyện và notebook | **Có**, các tệp `data/ALL_*.csv` |
| `04_model` | Mô hình và biểu đồ cũ | Không |

`setup.bat` và `run_pipeline.bat` ở chế độ `demo` hoặc `archive` đọc các tệp CSV trên, vì vậy không xóa `01_data_collection` và `03_data_train`.

Mã đang dùng nằm ở `pipeline/` (dữ liệu), `ml/` (mô hình) và `recommendation/` (gợi ý cấu hình).
