# -*- coding: utf-8 -*-
"""资产类型字典请求体（api-contract 11.2~11.4）。"""
from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class DictCreateBody(BaseModel):
    """11.2 手填新增（幂等）。"""

    type_name: str = Field(min_length=1, max_length=64)
    created_by_name: str = Field(min_length=1, max_length=64)


class DictMergeBody(BaseModel):
    """11.4 合并：source_ids 合并到 target_id。"""

    source_ids: List[int] = Field(min_length=1, max_length=100)
    target_id: int
    operator_name: str = Field(min_length=1, max_length=64)
