# Phương pháp học máy

| Bài toán | Dữ liệu và phương pháp |
|---|---|
| Ước lượng giá | Thông số và thương hiệu của CPU, GPU, RAM và SSD. Linear Regression, Random Forest, XGBoost, LightGBM, CatBoost. Chia nhóm theo model, chọn theo MAE validation, giữ test độc lập. |
| Dự báo thời gian | Chuỗi giá theo ngày cùng loại dữ liệu. Naive, trung bình động, Seasonal Naive và Holt giảm dần được kiểm định tiến theo thời gian. LightGBM đa kỳ có đánh giá thời gian riêng. |
| Phân cụm | CPU và GPU dùng StandardScaler, K-Means, Silhouette để chọn k và PCA để trực quan hóa. |
| Tối ưu cấu hình | CP-SAT giải bài toán ngân sách và tương thích. Điểm ước lượng nội bộ hỗ trợ sắp thứ tự. |

Các biến suy ra trực tiếp từ giá mục tiêu được loại khỏi đầu vào hồi quy. Chỉ số trên chuỗi mô phỏng phục vụ kiểm tra kỹ thuật. Với giá thật, sai số được tính gộp trên mọi sản phẩm: các ngày đầu dùng để chọn phương pháp, bảy ngày cuối dùng để báo cáo sai số. Kết quả nằm trong `reports/evaluation/forecast.json`.
