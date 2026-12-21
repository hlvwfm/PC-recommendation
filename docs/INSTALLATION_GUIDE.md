# Cài đặt và chạy trên Windows

Cài Python 3.11, Node.js với npm và MySQL 8. Khởi động dịch vụ MySQL, mở PowerShell trong thư mục dự án và chạy.

```powershell
.\setup.bat
.\start.bat
```

Setup cài dependency khóa phiên bản, tạo `.env` nếu thiếu, áp dụng migration, tạo quản trị viên local và nhập dữ liệu. Nếu kết nối mặc định bị từ chối, mở `.env` và điền thông tin MySQL của máy bạn rồi chạy lại setup. Thông tin đăng nhập quản trị được tạo trong `ADMIN_EMAIL` và `ADMIN_PASSWORD`. Giữ tệp này riêng tư.

Trang web tại [localhost:5173](http://127.0.0.1:5173/). API docs tại [localhost:8000/docs](http://127.0.0.1:8000/docs). Dùng `stop.bat` để dừng đúng các tiến trình của dự án. Nhật ký ở `logs/`.

```powershell
.\run_pipeline.bat --mode demo
.\train_models.bat
.\run_tests.bat
```

Nếu cần chạy notebook, cài `requirements-notebooks.txt` trong môi trường ảo rồi khởi động JupyterLab. Có thể thực thi toàn bộ bằng `python -m scripts.execute_notebooks` khi MySQL và các model đang sẵn sàng. Kiểm thử trình duyệt cần Playwright Python và Chromium hoặc Edge. Chạy `python tests/e2e/browser_check.py` sau khi khởi động dự án.
