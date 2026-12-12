# -*- coding: utf-8 -*-
"""PC 后台批次管理接口 schema。"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.batch import BatchTypeLiteral


class BatchCreateRequest(BaseModel):
    batch_type: BatchTypeLiteral
    batch_date: str = Field(description="YYYY-MM-DD")
    batch_name: Optional[str] = Field(default=None, max_length=64)


class BatchReopenRequest(BaseModel):
    pass


class BatchDetail(BaseModel):
    batch_id: int
    batch_type: Literal["full_zone", "daily"]
    batch_name: str
    batch_date: str
    status: Literal["open", "closed"]
    created_at: str
    closed_at: Optional[str] = None
    closed_by_name: Optional[str] = None
    is_deleted: int = 0
