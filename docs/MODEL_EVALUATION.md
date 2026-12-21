# Đánh giá mô hình

`train_models.bat` ghi metadata theo phiên bản trong `ml/artifacts/` và biểu đồ trong `reports/figures/`. Bảng `model_metrics` lưu metric theo thuật toán và tập kiểm định. Notebook 05 và 09 đọc kết quả huấn luyện từ registry.

Đánh giá hồi quy gồm MAE, RMSE, sMAPE, R², thời gian huấn luyện và suy luận. Mô hình thắng trên validation cần vượt baseline trung vị trên test để đủ điều kiện kích hoạt. Với forecast, thời điểm tạo đặc trưng nằm trước giá mục tiêu và dữ liệu test nằm sau cửa sổ huấn luyện. Notebook 06 ghi model dự báo dựa trên ngày, chân trời và biên sai số kinh nghiệm. Notebook 07 ghi inertia và Silhouette của phân cụm.

Biểu đồ và các tệp JSON phiên bản mới nhất nằm trong [reports/](../reports/).
