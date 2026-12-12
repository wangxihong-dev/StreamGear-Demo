# -*- coding: utf-8 -*-
"""认领接口请求体：直接勾选房间，不包含颜色分区参数。"""
from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class ClaimSubmitBody(BaseModel):
    batch_id: int
    claimer_name: str = Field(min_length=1, max_length=64)
    room_ids: List[int] = Field(min_length=1, max_length=100)


class ReassignBody(BaseModel):
    batch_id: int
    room_id: int
    new_claimer_name: str = Field(min_length=1, max_length=64)
    operator_name: str = Field(min_length=1, max_length=64)
