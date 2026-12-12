# -*- coding: utf-8 -*-
"""21.1 生成未提交催办文案请求体（F-24，纯文本不发送）。"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class ReminderRequest(BaseModel):
    batch_id: int = Field(..., description="目标批次；不存在/软删 4040；closed 也可催办")
    room_ids: Optional[List[int]] = Field(default=None, description="勾选的未提交房间")
    claimer_names: Optional[List[str]] = Field(default=None, description="勾选的负责人")

    @field_validator("claimer_names")
    @classmethod
    def _strip_names(cls, v):
        if v is None:
            return v
        return [name.strip() for name in v if name and name.strip()]
