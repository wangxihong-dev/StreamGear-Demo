# -*- coding: utf-8 -*-
"""room_claim 房间认领表（database.md 第 4 节，含 active_key STORED 生成列）。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Computed, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.common import created_at_column, pk_column


class RoomClaim(Base):
    __tablename__ = "room_claim"
    __table_args__ = (
        UniqueConstraint("batch_id", "room_id", "active_key", name="uk_claim_active"),
        Index("idx_claim_batch_claimer", "batch_id", "claimer_name"),
        Index("idx_claim_room", "batch_id", "room_id"),
        Index("idx_claim_status", "status"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    claim_id: Mapped[int] = pk_column()
    batch_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("stocktake.batch_id", name="fk_claim_batch", ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False,
    )
    room_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("room.room_id", name="fk_claim_room", ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False,
    )
    claim_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="zone", server_default="zone"
    )
    claimer_name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="active", server_default="active"
    )
    claimed_at: Mapped[datetime] = created_at_column()
    reassigned_to_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    reassigned_by_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    reassigned_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # 生成列：active 时锚点=room_id，非 active 为 NULL（MySQL 唯一索引允许多个 NULL）
    active_key: Mapped[Optional[int]] = mapped_column(
        BIGINT(unsigned=True),
        Computed(
            "CASE WHEN `status` = 'active' THEN room_id ELSE NULL END",
            persisted=True,
        ),
        nullable=True,
    )
