# -*- coding: utf-8 -*-
"""asset_type_dict 资产类型字典表（database.md 第 6 节，含自引用合并列）。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.common import bool_column, created_at_column, pk_column


class AssetTypeDict(Base):
    __tablename__ = "asset_type_dict"
    __table_args__ = (
        UniqueConstraint("type_name", name="uk_dict_type_name"),
        Index("idx_dict_enabled", "enabled", "source"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    dict_id: Mapped[int] = pk_column()
    type_name: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(
        String(16), nullable=False, default="user", server_default="user"
    )
    created_by_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = created_at_column()
    enabled: Mapped[int] = bool_column(1)
    merged_to_dict_id: Mapped[Optional[int]] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "asset_type_dict.dict_id",
            name="fk_dict_merged",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
