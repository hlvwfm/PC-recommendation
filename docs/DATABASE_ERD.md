# Sơ đồ quan hệ dữ liệu

```mermaid
erDiagram
    CATEGORIES ||--o{ COMPONENTS : groups
    COMPONENTS ||--|| COMPONENT_SPECS : describes
    COMPONENTS ||--o{ RETAILER_PRODUCTS : offers
    RETAILERS ||--o{ RETAILER_PRODUCTS : sells
    RETAILER_PRODUCTS ||--o{ PRICE_HISTORY : observes
    COMPONENTS ||--o{ DAILY_PRICE_SUMMARY : summarizes
    COMPONENTS ||--o{ BENCHMARKS : measures
    COMPONENTS ||--o{ PRICE_PREDICTIONS : predicts
    PIPELINE_RUNS ||--o{ PRICE_HISTORY : creates
    PIPELINE_RUNS ||--o{ RAW_RECORDS : snapshots
    PIPELINE_RUNS ||--o{ DATA_QUALITY_LOGS : records
    PIPELINE_RUNS ||--o{ PIPELINE_RUN_DETAILS : tracks
    PIPELINE_RUNS ||--o{ STAGING_COMPONENTS : quarantines
    MODEL_VERSIONS ||--o{ MODEL_METRICS : evaluates
    MODEL_VERSIONS ||--o{ PRICE_PREDICTIONS : generates
    USERS ||--o{ BUILDS : owns
    BUILDS ||--o{ BUILD_ITEMS : contains
    COMPONENTS ||--o{ BUILD_ITEMS : selected
    USERS ||--o{ PRICE_ALERTS : watches
    USERS ||--o{ WATCHLISTS : tracks
    USERS ||--o{ FAVORITE_COMPONENTS : likes
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ CHAT_SESSIONS : owns
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : contains
    USERS ||--o{ REFRESH_TOKENS : authenticates
```

Xem các migration trong `backend/alembic/versions/` để đối chiếu khóa và kiểu dữ liệu ở mức triển khai.
