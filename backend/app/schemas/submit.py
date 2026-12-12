# -*- coding: utf-8 -*-
"""提交相关请求体（api-contract 9.1~9.3）。"""
from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, Field

RoleLiteral = Literal["tech", "store_manager"]


class PreviewBody(BaseModel):
    """9.2 提交预览（可多房间，纯生成不写状态）。"""

    batch_id: int
    room_ids: List[int] = Field(min_length=1, max_length=200)
    photographer_role: RoleLiteral
    photographer_name: str = Field(min_length=1, max_length=64)


class SubmitBody(BaseModel):
    """9.3 房间提交。"""

    batch_id: int
    photographer_role: RoleLiteral
    photographer_name: str = Field(min_length=1, max_length=64)
    force: bool = False
