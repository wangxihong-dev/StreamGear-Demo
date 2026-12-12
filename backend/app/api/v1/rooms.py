# -*- coding: utf-8 -*-
"""房间相关 H5 路由（5.1 启用列表、8.5 本房间记录、9.1 pending、9.3 提交）。"""
from __future__ import annotations

import secrets
from typing import Optional

from anyio import CapacityLimiter, to_thread
from itsdangerous import BadSignature, URLSafeTimedSerializer

from fastapi import APIRouter, Depends, Query, Request, Response, HTTPException

from app.api.v1.exports import _file_response
from app.services import export_service
from app.core.deps import get_db
from app.core.response import envelope
from app.schemas.submit import SubmitBody
from app.services import record_service, room_service, submit_service

router = APIRouter(tags=["房间"])
# Single-worker deployment. Restart safely expires outstanding download grants.
_export_signer = URLSafeTimedSerializer(secrets.token_bytes(32), salt="submitted-room-xlsx")
_EXPORT_SECONDS = 3600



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
def room_submit(room_id: int, body: SubmitBody, request: Request, response: Response, db=Depends(get_db)):
    """9.3 房间提交（逐间写状态，不自动发群）。"""
    data = submit_service.submit_room(db, room_id, body)
    path = f"/api/v1/rooms/{room_id}/exports/{body.batch_id}"
    response.set_cookie("room_download", _export_signer.dumps([room_id, body.batch_id]),
                        max_age=_EXPORT_SECONDS, path=path, httponly=True,
                        secure=request.url.scheme == "https", samesite="strict")
    data["export_path"] = path
    return envelope(data=data)


@router.get("/rooms/{room_id}/exports/{batch_id}")
async def room_download(room_id: int, batch_id: int, request: Request, db=Depends(get_db)):
    try:
        scope = _export_signer.loads(request.cookies.get("room_download", ""), max_age=_EXPORT_SECONDS)
    except BadSignature:
        scope = None
    if scope != [room_id, batch_id]:
        raise HTTPException(403, "请在提交房间的浏览器内下载，下载授权有效期一小时")
    if not hasattr(request.app.state, "room_export_slots"):
        request.app.state.room_export_slots = CapacityLimiter(2)
    result = await to_thread.run_sync(export_service.export_stocktake, db, batch_id, [room_id],
                                      None, None, limiter=request.app.state.room_export_slots)
    response = _file_response(*result)
    response.headers["Cache-Control"] = "private, no-store"
    return response
