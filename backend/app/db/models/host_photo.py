# -*- coding: utf-8 -*-
"""host_photo 主机照片表：只关联批次/房间，不保存资产编码。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.common import created_at_column, pk_column


class HostPhoto(Base):
    __tablename__ = "host_photo"
    __table_args__ = (
        UniqueConstraint("submission_key", name="uq_host_photo_submission_key"),
        Index("idx_host_photo_batch_room", "batch_id", "room_id", "shot_at"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    host_photo_id: Mapped[int] = pk_column()
    batch_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("stocktake.batch_id", name="fk_host_photo_batch",
                   ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False,
    )
    room_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("room.room_id", name="fk_host_photo_room",
                   ondelete="RESTRICT", onupdate="RESTRICT"),
        nullable=False,
    )
    photographer_role: Mapped[str] = mapped_column(String(16), nullable=False)
    photographer_name: Mapped[str] = mapped_column(String(64), nullable=False)
    submission_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    photo_path: Mapped[str] = mapped_column(String(500), nullable=False)
    thumb_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    shot_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = created_at_column()
