# Tài liệu API

Swagger UI tại [localhost:8000/docs](http://127.0.0.1:8000/docs). API nghiệp vụ dùng tiền tố `/api/v1`.

| Tính năng | Đường dẫn |
|---|---|
| Tài khoản và sở thích | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/password`, `/auth/me`, `/users/me/preferences` |
| Danh mục | `/categories`, `/brands`, `/retailers`, `/components`, `/components/{id}` |
| Giá và mô hình | `/prices/{id}`, `/prices/{id}/history`, `/forecasts/{id}`, `/components/{id}/estimate`, `/benchmarks/{id}` |
| Cấu hình | `/compatibility`, `/recommendations`, `/recommendations/upgrades`, `/builds`, `/builds/{id}`, `/builds/{id}/share`, `/builds/shared/{code}`, `/comparisons` |
| Theo dõi và cảnh báo | `/watchlists`, `/watchlists/{component_id}`, `/alerts`, `/alerts/{id}`, `/notifications`, `/notifications/{id}` |
| Thị trường | `/analytics/summary`, `/analytics/live-batch`, `/analytics/trend`, `/analytics/movers` |
| Chat | `/chat/status`, `/chat/sessions`, `/chat/sessions/{id}/messages` |
| Quản trị | `/admin/overview`, `/admin/pipelines`, `/admin/models`, `/admin/users`, `/admin/settings`, `/admin/matching`, `/admin/components/import`, `/admin/components/export`, `/admin/audit` |

Dữ liệu riêng tư dùng JWT Bearer. Riêng `/builds/shared/{code}` mở cho người có mã chia sẻ và không trả thông tin chủ cấu hình. API quản trị kiểm tra vai trò. Lỗi thân yêu cầu thiếu hoặc sai kiểu trả HTTP 422 và trường lỗi. Danh mục hỗ trợ `q`, `category`, `brand`, `retailer`, `stock`, `min_price`, `max_price`, `socket`, `ddr`, `min_capacity`, `sort`, `page` và `size`.
