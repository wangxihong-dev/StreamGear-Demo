# -*- coding: utf-8 -*-
"""device_record 设备记录表（database.md 第 5 节，核心表）。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.common import bool_column, created_at_column, pk_column, updated_at_column


class DeviceRecord(Base):
    __tablename__ = "device_record"
    __table_args__ = (
        UniqueConstraint(
            "batch_id", "room_id", "asset_no", "dedup_key", name="uk_record_dedup"
        ),
        Index("idx_record_room_list", "batch_id", "room_id", "is_deleted"),
        Index("idx_record_batch_asset", "batch_id", "asset_no"),
        Index("idx_record_asset", "asset_no"),
        Index("idx_record_photographer", "photographer_name", "batch_id"),
        Index("idx_record_status", "batch_id", "status"),
        Index("idx_record_dashboard", "batch_id", "room_id", "is_deleted", "submitted_at"),
        Index("idx_record_damaged", "is_damaged"),
        Index("idx_record_shot_at", "shot_at"),
        # v0.3 重复编码处理待办：按批次 + 处理状态聚合
        Index("idx_record_dup_handle", "batch_id", "dup_handle_status"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    submission_key: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    record_id: Mapped[int] = pk_column()
    batch_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("stocktake.batch_id", name="fk_record_batch", ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False,
    )
    batch_type: Mapped[str] = mapped_column(String(16), nullable=False)
    room_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("room.room_id", name="fk_record_room", ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False,
    )
    room_name_snapshot: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    room_no: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    room_type: Mapped[str] = mapped_column(String(16), nullable=False)
    floor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    claim_type: Mapped[str] = mapped_column(String(16), nullable=False)
    photographer_role: Mapped[str] = mapped_column(String(16), nullable=False)
    photographer_name: Mapped[str] = mapped_column(String(64), nullable=False)

    asset_no: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    asset_type: Mapped[str] = mapped_column(String(64), nullable=False)
    asset_name: Mapped[str] = mapped_column(String(255), nullable=False)
    brand: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    sku: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    code_type: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="normal", server_default="normal"
    )
    is_damaged: Mapped[int] = bool_column(0)
    need_recheck: Mapped[int] = bool_column(0)

    tag_photo_path: Mapped[str] = mapped_column(String(500), nullable=False)
    tag_thumb_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    damage_photo_paths: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    damage_thumb_paths: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    damage_desc: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    duplicate_ref_room: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    duplicate_ref_record_id: Mapped[Optional[int]] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "device_record.record_id",
            name="fk_record_dupref",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
    # v0.3 重复编码处理闭环（F-23）：仅 duplicate_code 记录使用
    dup_handle_status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="pending",
        server_default="pending",
        comment="pending/relabeled/resolved",
    )
    dup_handle_remark: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    dup_handle_by_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    dup_handle_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    ocr_raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    is_deleted: Mapped[int] = bool_column(0)
    deleted_by_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    # 微秒精度，配合 dedup_key 生成列，保证每次软删除值唯一
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DATETIME(fsp=6), nullable=True)
    # 去重生成列（STORED，由数据库维护，ORM 不写入）：
    # 有效记录 deleted_at=NULL → 锚定固定常量 1970-01-01，保证同批次同房间同编号
    # 有效记录唯一；软删除记录 → 锚定删除时刻（微秒），释放编号可重拍。
    # 无码记录 asset_no=NULL，MySQL 唯一索引中 NULL 互不相等，仍可多行（不查重）。
    dedup_key: Mapped[Optional[datetime]] = mapped_column(
        DATETIME(fsp=6),
        Computed("IFNULL(deleted_at, '1970-01-01 00:00:00.000000')", persisted=True),
        nullable=True,
        comment="去重锚点：有效记录=固定常量(1970)，软删除=删除时刻(微秒)，解决唯一索引对NULL不生效",
    )

    shot_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()
