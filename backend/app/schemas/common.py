# -*- coding: utf-8 -*-
"""通用请求体：姓名类字段等跨模块复用的 Pydantic 模型。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class NameOnly(BaseModel):
    """仅带姓名的请求体（4.2 一键创建）。"""

    created_by_name: str = Field(min_length=1, max_length=64)
