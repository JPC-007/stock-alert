from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    DECIMAL,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Stock(Base):
    __tablename__ = "stocks"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(64))
    market: Mapped[str] = mapped_column(String(16))
    board: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="listed")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class WeeklyBar(Base):
    __tablename__ = "weekly_bars"
    __table_args__ = (UniqueConstraint("code", "week_end_date", name="uk_code_week"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), index=True)
    week_end_date: Mapped[date] = mapped_column(Date, index=True)
    low: Mapped[Decimal] = mapped_column(DECIMAL(18, 4))
    source: Mapped[str] = mapped_column(String(16), default="tushare")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class StockMetric(Base):
    __tablename__ = "stock_metrics"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    wl_12m: Mapped[Decimal] = mapped_column(DECIMAL(18, 4))
    wl_asof_date: Mapped[date] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AlertRule(Base):
    __tablename__ = "alert_rules"
    __table_args__ = (UniqueConstraint("code", "rule_type", name="uk_rule_code_type"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    rule_type: Mapped[str] = mapped_column(String(32), default="lte_wl")


class AlertEvent(Base):
    __tablename__ = "alert_events"
    __table_args__ = (
        UniqueConstraint("code", "trade_date", "rule_type", name="uk_event_day"),
        Index("idx_alert_trade_date", "trade_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), index=True)
    trade_date: Mapped[date] = mapped_column(Date)
    trigger_price: Mapped[Decimal] = mapped_column(DECIMAL(18, 4))
    wl_12m: Mapped[Decimal] = mapped_column(DECIMAL(18, 4))
    rule_type: Mapped[str] = mapped_column(String(32), default="lte_wl")
    sms_status: Mapped[str] = mapped_column(String(32), default="pending")
    sms_biz_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sms_message: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class JobRun(Base):
    __tablename__ = "job_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    job_name: Mapped[str] = mapped_column(String(64), index=True)
    start_time: Mapped[datetime] = mapped_column(DateTime)
    end_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="running")
    error_msg: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_count: Mapped[int] = mapped_column(Integer, default=0)
