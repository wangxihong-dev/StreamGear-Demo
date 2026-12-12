# -*- coding: utf-8 -*-
"""模型共用列工厂（database.md 常规约定）。"""
from __future__ import annotations

from sqlalchemy import DateTime, text
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import mapped_column


def pk_column():
    """BIGINT UNSIGNED AUTO_INCREMENT 主键。"""
    return mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)


def created_at_column():
    """created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP。"""
    return mapped_column(DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP"))


def updated_at_column():
    """updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP。

    MySQL 反射会把 DEFAULT 与 ON UPDATE 合并为一个子句文本，
    因此模型侧也用同一个 server_default 表达，保证 autogenerate 零漂移。
    """
    return mapped_column(
        DateTime,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
    )


def bool_column(default: int = 0):
    """TINYINT(1) 0/1 布尔列（含 Python 与 DB 双侧默认）。"""
    return mapped_column(
        TINYINT(1), nullable=False, default=default, server_default=str(default)
    )
