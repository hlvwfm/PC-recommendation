# Thiết kế pipeline dữ liệu

Extract đọc CSV gốc và ghép với thông số cùng URL. Chế độ live đọc JSON-LD nếu nguồn đã bật. Transform chuẩn hóa tên, loại sản phẩm, giá và thông số. Dữ liệu lỗi được ghi vào staging, còn ánh xạ không chắc chắn được xếp hàng xét duyệt. Load gom nhóm tên trùng, giữ URL nhà bán lẻ duy nhất và tự động gộp cùng một sản phẩm ở nhiều cửa hàng khi trùng model hoặc mã của hãng. Ngày và giá để trống khi thiếu dữ liệu nguồn.

Bronze lưu JSONL theo nguồn, ngày và ID batch. Silver lưu bảng sản phẩm và dữ liệu chờ. Gold lưu giá ngày và đầu vào mô hình. MySQL giữ khóa batch để cạnh tranh với worker khác. Chạy lại batch giữ khóa duy nhất quan sát, đồng bộ dữ liệu có thời điểm mới và kiểm tra giá mục tiêu. APScheduler điều phối batch nền theo chu kỳ mặc định 6 giờ, mỗi lượt chỉ đọc một số ít trang của mỗi cửa hàng đang bật. `pipeline.refresh_all` cập nhật toàn bộ danh mục của các cửa hàng đang bật.

```powershell
.\run_pipeline.bat --mode demo
.\run_pipeline.bat --mode archive --source hacom
.\.venv\Scripts\python.exe -m pipeline.refresh_all
```
