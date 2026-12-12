# -*- coding: utf-8 -*-
"""
SQLAlchemy 2.0 声明式基类与统一命名约定。

所有模型继承 ``Base``；表/索引/约束的显式名称以 database.md 为准（如 uk_*），
这里的命名约定是显式命名缺失时的兜底，便于 autogenerate 生成稳定名字。
"""
from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# 统一命名约定（索引/唯一约束/外键/主键/检查约束）
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """全模型声明式基类。"""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
