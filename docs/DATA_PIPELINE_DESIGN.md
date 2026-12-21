# Thiết kế pipeline dữ liệu

Extract đọc CSV gốc và ghép với thông số cùng URL. Chế độ live đọc JSON-LD nếu nguồn đã bật. Transform chuẩn hóa tên, loại sản phẩm, giá và thông số. Dữ liệu lỗi được ghi vào staging, còn ánh xạ không chắc chắn được xếp hàng xét duyệt. Load gom nhóm tên trùng và giữ URL nhà bán lẻ duy nhất. Ngày và giá để trống khi thiếu dữ liệu nguồn.

Bronze lưu JSONL theo nguồn, ngày và ID batch. Silver lưu bảng sản phẩm và dữ liệu chờ. Gold lưu giá ngày và đầu vào mô hình. MySQL giữ khóa batch để cạnh tranh với worker khác. Chạy lại batch giữ khóa duy nhất quan sát, đồng bộ dữ liệu có thời điểm mới và kiểm tra giá mục tiêu. APScheduler điều phối batch nền theo chu kỳ mặc định 6 giờ.

```powershell
.\run_pipeline.bat --mode demo
.\run_pipeline.bat --mode archive --source hacom
```
