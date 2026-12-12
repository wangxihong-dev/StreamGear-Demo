# -*- coding: utf-8 -*-
"""21.1 生成未提交催办文案（F-24，admin；纯文本不发送，无任何网络副作用）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_db, require_admin
from app.core.response import envelope
from app.schemas.reminder import ReminderRequest
from app.services import message_service

router = APIRouter(
    prefix="/admin/reminders",
    tags=["后台-催办"],
    dependencies=[Depends(require_admin)],
)


@router.post("")
def build_reminder(body: ReminderRequest, db=Depends(get_db)):
    """展开 room_ids ∪ claimer_names，只对未提交房间生成文案，已提交进 skipped。"""
    data = message_service.build_reminder(
        db, body.batch_id, body.room_ids, body.claimer_names
    )
    return envelope(data=data)
