# Phần cũ của dự án

Thư mục này giữ mã, notebook, dữ liệu và mô hình của phiên bản gốc (xem `LICENSE` và `THIRD_PARTY_NOTICES.md`), cùng các tệp của phiên bản hiện tại không còn dùng. Website hiện tại không chạy mã nào ở đây.

## Phiên bản gốc

| Thư mục | Nội dung | Còn được dùng? |
|---|---|---|
| `01_data_collection` | Mã thu thập và dữ liệu thô của năm cửa hàng | **Có**, các tệp CSV khai báo trong `SOURCES` (`pipeline/normalization.py`) |
| `02_data_processing` | Notebook làm sạch dữ liệu | Không |
| `03_data_train` | Dữ liệu huấn luyện và notebook | **Có**, các tệp `data/ALL_*.csv` |
| `04_model` | Mô hình và biểu đồ cũ | Không |

`setup.bat` và `run_pipeline.bat` ở chế độ `demo` hoặc `archive` đọc các tệp CSV trên, vì vậy không xóa `01_data_collection` và `03_data_train`.

## Tệp không còn dùng, chuyển vào ngày 28/12/2026

Mỗi tệp giữ nguyên đường dẫn cũ, chỉ thêm `legacy/` ở đầu. Ví dụ `legacy/scripts/verify_system.py` trước đây là `scripts/verify_system.py`. Muốn dùng lại thì chuyển về đường dẫn cũ.

| Đường dẫn trong `legacy/` | Trước đây dùng để làm gì | Vì sao không còn dùng |
|---|---|---|
| `ml/artifacts/20261202T…` (3 thư mục) | Ba lần huấn luyện mô hình đầu tiên, ngày 02/12/2026 | Không có trong bảng `model_versions`. Mô hình đang dùng là `20261224T170356Z-90da14` |
| `reports/figures/20261202T…` (3 thư mục) | Biểu đồ đánh giá của ba lần huấn luyện đó | Trang quản trị không mở đến |
| `reports/evaluation/live-batch.png`, `live-prices.png` | Ảnh chụp trang lượt thu thập và trang giá | Không tài liệu nào dùng. Ảnh mới là `website-*.png` |
| `frontend/public/pc-insight-hero.webp` | Ảnh lớn ở đầu trang chủ | Trang chủ hiện dùng `silicon-closeup.webp` |
| `scripts/verify_system.py` | Kiểm tra website, API và MySQL có phản hồi không | `start.bat` đã tự kiểm tra website và API khi khởi động |
| `docs/BASE_REPOSITORY_ANALYSIS.md`, `PROJECT_COMPLETION_REPORT.md`, `PROJECT_PROGRESS.md` (*) | Phân tích ban đầu, báo cáo bàn giao và tiến độ đầu tháng 12 | Số liệu cũ. Số mới ở `docs/TEST_REPORT.md` |
| `docs/thesis/` (*) | Luận văn bản đầu (tiếng Anh, tiếng Việt) và tệp giải thích, phản biện của bản đó | Bản mới hơn ở `docs/thesis/1.0/` |
| `nội dung bài làm/` (*) | Slide, tóm tắt quy trình và mã phân tích dữ liệu | Không được chương trình đọc |
| `logs/` (*) | Nhật ký thu thập, huấn luyện, kiểm thử cũ và một tệp báo lỗi của `grep` | Chỉ là nhật ký. Nhật ký mới ở `logs/` |

(*) Chỉ có trên máy của tác giả, không đưa lên GitHub.

Mã đang dùng nằm ở `pipeline/` (dữ liệu), `ml/` (mô hình) và `recommendation/` (gợi ý cấu hình).
