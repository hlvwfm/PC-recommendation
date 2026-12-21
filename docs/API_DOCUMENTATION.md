# Tài liệu API

Swagger UI tại [localhost:8000/docs](http://127.0.0.1:8000/docs). API nghiệp vụ dùng tiền tố `/api/v1`.

| Tính năng | Đường dẫn |
|---|---|
| Tài khoản và sở thích | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/me`, `/users/me/preferences` |
| Danh mục | `/categories`, `/brands`, `/retailers`, `/components`, `/components/{id}` |
| Giá và mô hình | `/prices/{id}`, `/prices/{id}/history`, `/forecasts/{id}`, `/components/{id}/estimate`, `/benchmarks/{id}` |
| Cấu hình | `/compatibility`, `/recommendations`, `/recommendations/upgrades`, `/builds`, `/comparisons` |
| Theo dõi, yêu thích và cảnh báo | `/watchlists`, `/favorites`, `/alerts`, `/notifications` |
| Thị trường | `/analytics/summary`, `/analytics/trend`, `/analytics/movers` |
| Chat | `/chat/status`, `/chat/sessions`, `/chat/sessions/{id}/messages` |
| Quản trị | `/admin/overview`, `/admin/pipelines`, `/admin/models`, `/admin/users`, `/admin/settings`, `/admin/matching` |

Dữ liệu riêng tư dùng JWT Bearer. API quản trị kiểm tra vai trò. Lỗi thân yêu cầu thiếu hoặc sai kiểu trả HTTP 422 và trường lỗi. Danh mục hỗ trợ `q`, `category`, `brand`, `retailer`, `stock`, `min_price`, `max_price`, `sort`, `page` và `size`.
