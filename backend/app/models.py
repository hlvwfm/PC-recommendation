"""Schema lưu danh mục, giá, pipeline và dữ liệu người dùng."""
from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, false, func
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Timestamp:
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class Category(Base):
    __tablename__ = "categories"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    label: Mapped[str] = mapped_column(String(80))


class Retailer(Base):
    __tablename__ = "retailers"
    code: Mapped[str] = mapped_column(String(30), primary_key=True)
    label: Mapped[str] = mapped_column(String(80))
    website: Mapped[str] = mapped_column(String(255))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class Component(Base, Timestamp):
    __tablename__ = "components"
    id: Mapped[int] = mapped_column(primary_key=True)
    match_key: Mapped[str] = mapped_column(String(64), unique=True)
    category: Mapped[str] = mapped_column(ForeignKey("categories.code"), index=True)
    name: Mapped[str] = mapped_column(String(500))
    brand: Mapped[str | None] = mapped_column(String(80), index=True)
    model: Mapped[str | None] = mapped_column(String(160))
    image_url: Mapped[str | None] = mapped_column(String(2048))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class ComponentSpec(Base):
    __tablename__ = "component_specs"
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id", ondelete="CASCADE"), primary_key=True)
    values: Mapped[dict] = mapped_column(JSON)
    provenance: Mapped[dict] = mapped_column(JSON)


class Offer(Base, Timestamp):
    __tablename__ = "retailer_products"
    id: Mapped[int] = mapped_column(primary_key=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"), index=True)
    retailer: Mapped[str] = mapped_column(ForeignKey("retailers.code"))
    url_key: Mapped[str] = mapped_column(String(64), unique=True)
    url: Mapped[str] = mapped_column(String(2048))
    sku: Mapped[str | None] = mapped_column(String(120))
    price: Mapped[int | None] = mapped_column(BigInteger)
    list_price: Mapped[int | None] = mapped_column(BigInteger)
    stock: Mapped[str] = mapped_column(String(20), default="unknown")
    observed_at: Mapped[datetime | None] = mapped_column(DateTime)
    confidence: Mapped[int] = mapped_column(Integer, default=100)


class PipelineRun(Base, Timestamp):
    __tablename__ = "pipeline_runs"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    source: Mapped[str] = mapped_column(String(30), index=True)
    mode: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(24), index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    records: Mapped[int] = mapped_column(Integer, default=0)
    valid: Mapped[int] = mapped_column(Integer, default=0)
    invalid: Mapped[int] = mapped_column(Integer, default=0)
    inserted: Mapped[int] = mapped_column(Integer, default=0)
    updated: Mapped[int] = mapped_column(Integer, default=0)
    snapshots: Mapped[int] = mapped_column(Integer, default=0)
    retries: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)


class RawRecord(Base):
    __tablename__ = "raw_records"
    batch_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id"), primary_key=True)
    source: Mapped[str] = mapped_column(String(30), primary_key=True)
    relative_path: Mapped[str] = mapped_column(String(1024))
    count: Mapped[int] = mapped_column()


class QualityLog(Base):
    __tablename__ = "data_quality_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id"), index=True)
    source: Mapped[str] = mapped_column(String(30))
    issue: Mapped[str] = mapped_column(String(60))
    count: Mapped[int] = mapped_column()
    example: Mapped[str | None] = mapped_column(String(500))


class MatchCandidate(Base):
    __tablename__ = "product_matching_queue"
    __table_args__ = (UniqueConstraint("offer_id", "candidate_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(ForeignKey("retailer_products.id"))
    candidate_id: Mapped[int] = mapped_column(ForeignKey("components.id"))
    score: Mapped[int] = mapped_column()
    status: Mapped[str] = mapped_column(String(20), default="pending")


class PriceHistory(Base):
    __tablename__ = "price_history"
    __table_args__ = (
        UniqueConstraint("offer_id", "observed_at", "is_synthetic", name="uq_observation"),
        Index("ix_history_component_mode_time", "component_id", "is_synthetic", "observed_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"))
    offer_id: Mapped[int] = mapped_column(ForeignKey("retailer_products.id"))
    batch_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id"))
    observed_at: Mapped[datetime] = mapped_column(DateTime)
    price: Mapped[int] = mapped_column(BigInteger)
    is_synthetic: Mapped[bool] = mapped_column(Boolean)


class DailyPrice(Base):
    __tablename__ = "daily_price_summary"
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"), primary_key=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    price_min: Mapped[int] = mapped_column(BigInteger)
    price_avg: Mapped[int] = mapped_column(BigInteger)
    observations: Mapped[int] = mapped_column()


class User(Base, Timestamp):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default="user")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class Build(Base, Timestamp):
    __tablename__ = "builds"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    budget: Mapped[int | None] = mapped_column(BigInteger)
    share_code: Mapped[str | None] = mapped_column(String(64), unique=True)


class BuildItem(Base):
    __tablename__ = "build_items"
    build_id: Mapped[int] = mapped_column(ForeignKey("builds.id", ondelete="CASCADE"), primary_key=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"), primary_key=True)
    offer_id: Mapped[int | None] = mapped_column(ForeignKey("retailer_products.id"))
    quantity: Mapped[int] = mapped_column()
    owned: Mapped[bool] = mapped_column(Boolean,default=False,server_default=false())


class Watch(Base, Timestamp):
    __tablename__ = "watchlists"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"), primary_key=True)


class Alert(Base, Timestamp):
    __tablename__ = "price_alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"))
    retailer: Mapped[str | None] = mapped_column(ForeignKey("retailers.code"))
    target: Mapped[int] = mapped_column(BigInteger)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    triggered: Mapped[bool] = mapped_column(Boolean, default=False)


class Notification(Base, Timestamp):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(String(300))
    read: Mapped[bool] = mapped_column(Boolean, default=False)


class Setting(Base):
    __tablename__ = "system_settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)


class AuditLog(Base, Timestamp):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(60))
    details: Mapped[dict] = mapped_column(JSON)


class ModelVersion(Base, Timestamp):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("task", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    task: Mapped[str] = mapped_column(String(80), index=True)
    version: Mapped[str] = mapped_column(String(64))
    data_mode: Mapped[str] = mapped_column(String(12))
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    metadata_json: Mapped[dict] = mapped_column(JSON)


class TrainingRun(Base, Timestamp):
    __tablename__ = "training_runs"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    status: Mapped[str] = mapped_column(String(24))
    message: Mapped[str | None] = mapped_column(Text)


class Forecast(Base):
    __tablename__ = "price_predictions"
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"), primary_key=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, primary_key=True)
    model_version: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    generated_at: Mapped[datetime] = mapped_column(DateTime)
    series: Mapped[dict] = mapped_column(JSON)


class ChatSession(Base, Timestamp):
    __tablename__ = "chat_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))


class ChatMessage(Base, Timestamp):
    __tablename__ = "chat_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)


class Role(Base):
    __tablename__ = "roles"
    code: Mapped[str] = mapped_column(String(16),primary_key=True)
    label: Mapped[str] = mapped_column(String(80))


class Preference(Base, Timestamp):
    __tablename__ = "user_preferences"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id",ondelete="CASCADE"),primary_key=True)
    values: Mapped[dict] = mapped_column(JSON)


class Brand(Base):
    __tablename__ = "brands"
    name: Mapped[str] = mapped_column(String(80),primary_key=True)


class StagingComponent(Base):
    __tablename__ = "staging_components"
    batch_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id"),primary_key=True)
    source: Mapped[str] = mapped_column(String(30),primary_key=True)
    line_number: Mapped[int] = mapped_column(primary_key=True)
    issues: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict] = mapped_column(JSON)


class Benchmark(Base, Timestamp):
    __tablename__ = "benchmarks"
    __table_args__ = (UniqueConstraint("component_id","label","source"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"),index=True)
    label: Mapped[str] = mapped_column(String(100))
    score: Mapped[int] = mapped_column(BigInteger)
    source: Mapped[str] = mapped_column(String(120))
    source_url: Mapped[str] = mapped_column(String(2048))


class CompatibilityRule(Base):
    __tablename__ = "compatibility_rules"
    key: Mapped[str] = mapped_column(String(45),primary_key=True)
    label: Mapped[str] = mapped_column(String(130))
    unknown_behavior: Mapped[str] = mapped_column(String(40))


class RecommendationRecord(Base, Timestamp):
    __tablename__ = "recommendation_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id",ondelete="SET NULL"),index=True)
    request_data: Mapped[dict] = mapped_column(JSON)
    options: Mapped[dict] = mapped_column(JSON)


class Favorite(Base, Timestamp):
    __tablename__ = "favorite_components"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id",ondelete="CASCADE"),primary_key=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"),primary_key=True)


class ModelMetric(Base):
    __tablename__ = "model_metrics"
    model_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id",ondelete="CASCADE"),primary_key=True)
    method: Mapped[str] = mapped_column(String(80),primary_key=True)
    split: Mapped[str] = mapped_column(String(20),primary_key=True)
    values: Mapped[dict] = mapped_column(JSON)


class PipelineStep(Base):
    __tablename__ = "pipeline_run_details"
    batch_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id",ondelete="CASCADE"),primary_key=True)
    step: Mapped[str] = mapped_column(String(32),primary_key=True)
    status: Mapped[str] = mapped_column(String(18))
    duration_ms: Mapped[int] = mapped_column()
    metadata_json: Mapped[dict] = mapped_column(JSON)
