# -*- coding: utf-8 -*-
"""stocktake 批次表（软删与有效批次 active_key）。"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Computed,
    Date,
    DateTime,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.common import created_at_column, pk_column
from app.db.models.common import bool_column


class Stocktake(Base):
    __tablename__ = "stocktake"
    __table_args__ = (
        # v0.3：有效批次（active_key=1）同日同类型唯一；软删后 active_key=NULL 可重建
        UniqueConstraint(
            "batch_date", "batch_type", "active_key", name="uk_stocktake_date_type"
        ),
        Index("idx_stocktake_type_date", "batch_type", "batch_date"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    batch_id: Mapped[int] = pk_column()
    batch_type: Mapped[str] = mapped_column(String(16), nullable=False, comment="full_zone/daily")
    batch_name: Mapped[str] = mapped_column(String(64), nullable=False)
    batch_date: Mapped[date] = mapped_column(Date, nullable=False, comment="批次日期")
    created_by_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    closed_by_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="open", server_default="open"
    )
    # v0.3 软删标记（非空批次级联删除置 1）
    is_deleted: Mapped[int] = bool_column(0)
    # v0.3 生成列：有效批次锚定常量 1，软删为 NULL（MySQL 唯一索引允许多个 NULL）
    active_key: Mapped[Optional[int]] = mapped_column(
        TINYINT(unsigned=True),
        Computed("CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END", persisted=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = created_at_column()
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    # v0.3 软删时间（仅记时间，不记删除人）
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
