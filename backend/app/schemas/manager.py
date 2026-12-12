# -*- coding: utf-8 -*-
"""店长房间接口请求体（api-contract 7.1~7.2）。"""
from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class ManagerRoomsSaveBody(BaseModel):
    """7.2 保存店长负责房间（全量覆盖）。"""

    store_manager_name: str = Field(min_length=1, max_length=64)
    room_ids: List[int] = Field(default_factory=list, max_length=500)
