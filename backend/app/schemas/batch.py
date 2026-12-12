# -*- coding: utf-8 -*-
"""批次接口请求体（api-contract 4.1~4.4）。"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class FullZoneCreateBody(BaseModel):
    """4.2 一键创建当天集中盘点批次。"""

    created_by_name: str = Field(min_length=1, max_length=64)


class BatchCloseBody(BaseModel):
    """4.3 结束批次。"""

    closed_by_name: str = Field(min_length=1, max_length=64)


BatchTypeLiteral = Literal["full_zone", "daily"]
