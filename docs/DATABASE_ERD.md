# Sơ đồ quan hệ dữ liệu

Cơ sở dữ liệu có 34 bảng nghiệp vụ và bảng `alembic_version`.

```mermaid
erDiagram
    CATEGORIES ||--o{ COMPONENTS : groups
    COMPONENTS ||--|| COMPONENT_SPECS : describes
    COMPONENTS ||--o{ RETAILER_PRODUCTS : offers
    RETAILERS ||--o{ RETAILER_PRODUCTS : sells
    COMPONENTS ||--o{ PRICE_HISTORY : prices
    RETAILER_PRODUCTS ||--o{ PRICE_HISTORY : observes
    COMPONENTS ||--o{ DAILY_PRICE_SUMMARY : summarizes
    COMPONENTS ||--o{ BENCHMARKS : measures
    COMPONENTS ||--o{ PRICE_PREDICTIONS : predicts
    RETAILER_PRODUCTS ||--o{ PRODUCT_MATCHING_QUEUE : proposes
    COMPONENTS ||--o{ PRODUCT_MATCHING_QUEUE : candidate
    PIPELINE_RUNS ||--o{ PRICE_HISTORY : creates
    PIPELINE_RUNS ||--o{ RAW_RECORDS : snapshots
    PIPELINE_RUNS ||--o{ DATA_QUALITY_LOGS : records
    PIPELINE_RUNS ||--o{ PIPELINE_RUN_DETAILS : tracks
    PIPELINE_RUNS ||--o{ STAGING_COMPONENTS : quarantines
    MODEL_VERSIONS ||--o{ MODEL_METRICS : evaluates
    MODEL_VERSIONS ||--o{ PRICE_PREDICTIONS : generates
    USERS ||--o| USER_PREFERENCES : prefers
    USERS ||--o{ BUILDS : owns
    BUILDS ||--o{ BUILD_ITEMS : contains
    COMPONENTS ||--o{ BUILD_ITEMS : selected
    RETAILER_PRODUCTS |o--o{ BUILD_ITEMS : bought_from
    USERS ||--o{ PRICE_ALERTS : watches
    COMPONENTS ||--o{ PRICE_ALERTS : alerts
    RETAILERS |o--o{ PRICE_ALERTS : limits
    USERS ||--o{ WATCHLISTS : tracks
    COMPONENTS ||--o{ WATCHLISTS : watched
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ CHAT_SESSIONS : owns
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : contains
    USERS ||--o{ REFRESH_TOKENS : authenticates
    USERS |o--o{ AUDIT_LOGS : acts
    USERS |o--o{ RECOMMENDATION_HISTORY : requests
    ROLES
    BRANDS
    COMPATIBILITY_RULES
    SYSTEM_SETTINGS
    TRAINING_RUNS
```

Năm bảng cuối không có khóa ngoại. Một số bảng chưa được dùng hết:

- `benchmarks` còn trống, vì chưa có bộ số đo có nguồn để nhập.
- `roles`, `brands` và `compatibility_rules` chỉ được ghi khi cài đặt hoặc nhập dữ liệu. Quy tắc tương thích thật nằm trong `recommendation/compatibility.py`.
- `recommendation_history` lưu yêu cầu gợi ý, không gắn với người dùng và chưa có màn hình xem lại.

Xem các migration trong `backend/alembic/versions/` để đối chiếu khóa và kiểu dữ liệu.
