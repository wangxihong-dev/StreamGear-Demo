# -*- coding: utf-8 -*-
"""room 房间主数据表（database.md 第 3 节；v0.3.1 增 is_deleted/deleted_at/active_key）。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Computed, DateTime, Index, Integer, String, UniqueConstraint
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.common import bool_column, created_at_column, pk_column, updated_at_column


class Room(Base):
    __tablename__ = "room"
    __table_args__ = (
        # v0.3.1：有效房间（active_key=1）room_name 全局唯一；软删后 active_key=NULL 可重建同名
        UniqueConstraint("room_name", "active_key", name="uk_room_name"),
        Index("idx_room_filter", "enabled", "room_type", "floor"),
        Index("idx_room_owner", "owner_store_manager"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    room_id: Mapped[int] = pk_column()
    room_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="显示名称，全局唯一")
    room_no: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, comment="业务编号")
    room_type: Mapped[str] = mapped_column(
        String(16), nullable=False, comment="live_room/storage/other"
    )
    floor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    owner_store_manager: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    enabled: Mapped[int] = bool_column(1)
    remark: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # v0.3.1 房间软删标记（all_history 级联删除置 1）
    is_deleted: Mapped[int] = bool_column(0)
    # v0.3.1 软删时间（仅记时间，不记删除人）
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    # v0.3.1 生成列：有效房间锚定常量 1，软删为 NULL（MySQL 唯一索引允许多个 NULL）
    active_key: Mapped[Optional[int]] = mapped_column(
        TINYINT(unsigned=True),
        Computed("CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END", persisted=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()
