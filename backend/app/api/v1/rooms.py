# -*- coding: utf-8 -*-
"""房间相关 H5 路由（5.1 启用列表、8.5 本房间记录、9.1 pending、9.3 提交）。"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_db
from app.core.response import envelope
from app.schemas.submit import SubmitBody
from app.services import record_service, room_service, submit_service

router = APIRouter(tags=["房间"])


@router.get("/rooms/enabled")
def enabled_rooms(
    batch_id: Optional[int] = Query(default=None),
    owner_name: Optional[str] = Query(default=None),
    db=Depends(get_db),
):
    """5.1 启用房间列表：技术视图传 batch_id；店长视图传 owner_name。"""
    if owner_name is not None:
        data = room_service.enabled_manager_view(db, owner_name)
    else:
        if batch_id is None:
            from app.core.response import param_error
            raise param_error("技术视图必须传 batch_id")
        data = room_service.enabled_tech_view(db, batch_id)
    return envelope(data=data)


@router.get("/rooms/{room_id}/records")
def room_records(
    room_id: int,
    batch_id: Optional[int] = Query(default=None),
    photographer_role: str = Query(default="tech"),
    db=Depends(get_db),
):
    """8.5 本房间记录列表与统计（店长不传 batch_id）。"""
    data = record_service.room_records(db, room_id, batch_id, photographer_role)
    return envelope(data=data)


@router.get("/rooms/{room_id}/pending")
def room_pending(
    room_id: int,
    batch_id: int = Query(...),
    operator_name: str = Query(...),
    db=Depends(get_db),
):
    """9.1 未处理项检查。"""
    data = submit_service.pending(db, room_id, batch_id, operator_name)
    return envelope(data=data)


@router.post("/rooms/{room_id}/submit")
def room_submit(room_id: int, body: SubmitBody, db=Depends(get_db)):
    """9.3 房间提交（逐间写状态，不自动发群）。"""
    data = submit_service.submit_room(db, room_id, body)
    return envelope(data=data)
