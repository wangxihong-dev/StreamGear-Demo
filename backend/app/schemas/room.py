# -*- coding: utf-8 -*-
"""房间接口请求体（api-contract 5.2~5.7）。"""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

RoomTypeLiteral = Literal["live_room", "storage", "other"]


class RoomBody(BaseModel):
    """5.4 新增 / 5.5 全量编辑（同一结构）。"""

    room_name: str = Field(min_length=1, max_length=64)
    room_no: Optional[str] = Field(default=None, max_length=32)
    room_type: RoomTypeLiteral
    floor: Optional[int] = Field(default=None, ge=-99, le=999)
    owner_store_manager: Optional[str] = Field(default=None, max_length=64)
    remark: Optional[str] = Field(default=None, max_length=255)


class EnabledBody(BaseModel):
    """5.6 单个启用/停用。"""

    enabled: int = Field(ge=0, le=1)


class BatchDisableBody(BaseModel):
    """5.6 批量停用。"""

    room_ids: List[int] = Field(min_length=1, max_length=500)


class BatchEnableBody(BaseModel):
    """批量启用（5.6 仅契约化了停用，批量启用供后台使用，保持结构一致）。"""

    room_ids: List[int] = Field(min_length=1, max_length=500)
