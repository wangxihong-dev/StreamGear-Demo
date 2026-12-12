# -*- coding: utf-8 -*-
"""提交预览（api-contract 9.2）；9.1/9.3 挂在 rooms 路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_db
from app.core.response import envelope
from app.schemas.submit import PreviewBody
from app.services import submit_service

router = APIRouter(prefix="/submit", tags=["提交与群消息"])


@router.post("/preview")
def preview(body: PreviewBody, db=Depends(get_db)):
    """9.2 提交预览（纯生成、不写状态，可多房间）。"""
    data = submit_service.preview(db, body)
    return envelope(data=data)
