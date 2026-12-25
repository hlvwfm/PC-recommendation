# Tài liệu API

Swagger UI tại [localhost:8000/docs](http://127.0.0.1:8000/docs). API nghiệp vụ dùng tiền tố `/api/v1`.

| Tính năng | Đường dẫn |
|---|---|
| Tài khoản và sở thích | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/password`, `/auth/me`, `/users/me/preferences` |
| Danh mục | `/categories`, `/brands`, `/retailers`, `/components`, `/components/{id}` |
| Giá và mô hình | `/prices/{id}`, `/prices/{id}/history`, `/forecasts/{id}`, `/components/{id}/estimate` |
| Cấu hình | `/compatibility`, `/recommendations`, `/recommendations/upgrades`, `/recommendations/replacements`, `/builds`, `/builds/{id}`, `/builds/{id}/share`, `/builds/shared/{code}`, `/comparisons` |
| Theo dõi và cảnh báo | `/watchlists`, `/watchlists/{component_id}`, `/alerts`, `/alerts/{id}`, `/notifications`, `/notifications/{id}` |
| Thị trường | `/analytics/summary`, `/analytics/live-batch`, `/analytics/trend`, `/analytics/movers` |
| Chat | `/chat/status`, `/chat/sessions`, `/chat/sessions/{id}/messages` |
| Quản trị | `/admin/overview`, `/admin/pipelines`, `/admin/models`, `/admin/users`, `/admin/settings`, `/admin/matching`, `/admin/components/import`, `/admin/components/export`, `/admin/audit` |

`/recommendations` nhận `max_shops` là 2, 3 hoặc bỏ trống, và `in_stock_only` để chỉ chọn món được ghi là còn hàng. Trong `/components/{id}`, `whole_pc_only` cho biết giá có thể chỉ áp dụng khi mua cả bộ PC.

`/recommendations/replacements` tìm tối đa ba món thay cho một linh kiện hết hàng. Thân yêu cầu gồm `request` (yêu cầu gợi ý ban đầu), `build` (các linh kiện đang chọn), `category` và `skip` (mã các món đã báo hết hàng).

Dữ liệu riêng tư dùng JWT Bearer. Riêng `/builds/shared/{code}` mở cho người có mã chia sẻ và không trả thông tin chủ cấu hình. API quản trị kiểm tra vai trò. Lỗi thân yêu cầu thiếu hoặc sai kiểu trả HTTP 422 và trường lỗi. Danh mục hỗ trợ `q`, `category`, `brand`, `retailer`, `stock`, `min_price`, `max_price`, `socket`, `ddr`, `min_capacity`, `sort`, `page` và `size`.
