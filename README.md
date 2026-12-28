# PC Insight AI

Ứng dụng theo dõi và so sánh giá linh kiện PC, dự báo giá và đề xuất cấu hình theo ngân sách. Website tiếng Việt dùng React, FastAPI, MySQL 8 và worker APScheduler.

## Chạy trên Windows

Cần Python 3.11, Node.js và MySQL 8 đang chạy. Từ thư mục dự án, chạy.

```powershell
.\setup.bat
.\start.bat
```

- [Website PC Insight AI](http://127.0.0.1:5173/)
- [Swagger UI](http://127.0.0.1:8000/docs)
- [Hướng dẫn cài đặt](docs/INSTALLATION_GUIDE.md) và [kịch bản demo](docs/DEMO_GUIDE.md)
- [Báo cáo kiểm thử](docs/TEST_REPORT.md)

Bản cài mới từ repository này nhập giá lưu trong các tệp CSV, ghi nhận từ 17 đến 23/04/2026, không phải giá mới nhất dùng trong đồ án. Biểu đồ lịch sử ở chế độ demo là dữ liệu mô phỏng và có nhãn riêng. Phần ước lượng giá và liên kết đến trang dự báo chỉ xuất hiện sau khi chạy .\train_models.bat. Tài khoản quản trị local được tạo trong tệp .env ở lần đầu chạy setup. OpenAI chạy khi đã cấu hình khóa và tên mô hình ở backend.

Dùng .\stop.bat để dừng dự án. Lệnh .\run_pipeline.bat --mode demo chạy batch thủ công, .\train_models.bat huấn luyện các mô hình và .\run_tests.bat thực hiện kiểm thử.

## Chạy bằng Docker hoặc Kiri

Chỉ cần cài Docker hoặc [Kiri](https://github.com/libracoder/kiri), không cần cài Python, Node.js hay MySQL. Từ thư mục dự án, chạy một trong hai lệnh.

```powershell
docker compose up -d --build                  # Docker
docker --context kiri compose up -d --build   # Kiri
```

Lần đầu chạy sẽ tải thư viện và nhập dữ liệu ban đầu, mất vài phút. Sau đó mở [website](http://127.0.0.1:5173/). Tài khoản quản trị mặc định là admin@pc-insight.local với mật khẩu pcinsight-admin, có thể đổi bằng biến ADMIN_EMAIL và ADMIN_PASSWORD trong tệp .env. Mô hình dự báo giá chưa có sẵn, huấn luyện bằng lệnh `docker compose exec backend python -m ml.train` (với Kiri thêm `--context kiri` sau `docker`). Dừng bằng `docker compose down`, thêm `-v` nếu muốn xóa cả dữ liệu. Nếu đang chạy .\start.bat thì dừng bằng .\stop.bat trước vì hai cách dùng chung cổng 5173 và 8000.

## Repository gốc

# 🖥️ PC Component Recommendation & Pricing Engine (DACS)

An end-to-end Data Science and Machine Learning project designed to collect, process, analyze, and build a smart recommendation engine for personal computers and hardware components.

---

## 📂 Project Structure

The project is structured into modular pipelines covering data engineering, exploratory data analysis, machine learning modeling, and heuristic recommendation:

```text
D:\DACSM\
│
├── legacy/01_data_collection/      # Web crawling scripts & raw data from 5 major retailers 
│                            # (GearVN, Hacom, MemoryZone, NguyenCongPC, PhongVu)
│
├── legacy/02_data_processing/      # Data cleaning, text parsing (Regex), and creating ML_Ready datasets
│
├── legacy/03_data_train/           # Feature engineering, dataset splitting, and K-Means clustering
│
├── legacy/04_model/                # Machine Learning models, training scripts, evaluation metrics, 
│   ├── trained/             # Trained models (.pkl, .cbm for XGBoost, LightGBM, CatBoost, RF)
│   ├── clusters/            # K-Means clustering results and market segmentation profiles
│   └── figures/             # Evaluation charts, heatmaps, residual plots, and dashboards
│
└── legacy/nội dung bài làm/ # Final project report (.pdf), presentation slides, and documentation
```

🚀 Các Tính năng & Pipeline Chính
Thu thập & Kỹ thuật Dữ liệu (Data Engineering):

Tự động cào dữ liệu web (Web Scraping) sử dụng Selenium và BeautifulSoup từ 5 hệ thống bán lẻ công nghệ lớn tại Việt Nam.

Xử lý và làm sạch dữ liệu lớn, bóc tách thông số kỹ thuật bằng Regex và Pandas, xử lý giá trị thiếu và chuẩn hóa thuộc tính phần cứng (CPU, GPU, RAM, Mainboard, SSD, PSU, Màn hình, Laptop, PC bộ).

Học máy không giám sát (Phân cụm thị trường):

Áp dụng thuật toán K-Means Clustering kết hợp giảm chiều dữ liệu PCA để phân khúc các dòng sản phẩm linh kiện và laptop theo tầm giá và hiệu năng.

Đánh giá chất lượng cụm bằng phương pháp Silhouette Score và Elbow Method.

Học máy có giám sát (Dự đoán giá & Chấm điểm):

Huấn luyện và so sánh đa dạng các mô hình Machine Learning: LightGBM, XGBoost, CatBoost và Random Forest.

Tối ưu hóa siêu tham số, phân tích biểu đồ sai số (residuals), độ quan trọng của đặc trưng (feature importance) và độ chênh lệch overfit.

Engine Tư vấn Cấu hình PC (PC Builder Engine):

Xây dựng thuật toán kết hợp giữa dự đoán giá của Machine Learning và các ràng buộc kỹ thuật (Hard Constraints) để đưa ra gợi ý cấu hình máy tính cân đối nhất cho người dùng.

🛠️ Công nghệ Sử dụng
Ngôn ngữ lập trình: Python

Xử lý & Phân tích Dữ liệu: Pandas, NumPy, Scikit-Learn

Machine Learning: LightGBM, XGBoost, CatBoost, Random Forest

Trực quan hóa: Matplotlib, Seaborn

Thu thập Dữ liệu: Selenium, BeautifulSoup



-- Chạy script crawl data
.\.venv\Scripts\python.exe -m pipeline.run_batch --source gearvn --mode live


workflow: audit -> plan -> prototype -> feature -> merge