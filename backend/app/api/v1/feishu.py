# -*- coding: utf-8 -*-
"""飞书发送（api-contract 9.4）。"""
from __future__ import annotations

from fastapi import APIRouter

from app.core.response import envelope
from app.schemas.feishu import FeishuSendBody
from app.services import feishu_service

router = APIRouter(prefix="/feishu", tags=["提交与群消息"])


@router.post("/send")
def send(body: FeishuSendBody):
    """9.4 飞书发送（始终 200，逐条 results；失败不阻塞）。"""
    items = [item.model_dump() for item in body.items]
    data = feishu_service.send_messages(body.photographer_role, items)
    return envelope(data=data)
