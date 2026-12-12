# -*- coding: utf-8 -*-
"""飞书发送请求体（api-contract 9.4）。"""
from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, Field


class FeishuItem(BaseModel):
    """单条房间消息（文本为用户确认后的最终文本，后端不再重生成）。"""

    room_id: int
    text: str = Field(min_length=1, max_length=4000)


class FeishuSendBody(BaseModel):
    photographer_role: Literal["tech", "store_manager"]
    items: List[FeishuItem] = Field(min_length=1, max_length=200)
