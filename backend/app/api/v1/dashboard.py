# -*- coding: utf-8 -*-
"""看板与后台记录总览；不包含颜色筛选或颜色统计。"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_db, pagination, require_admin
from app.core.response import envelope
from app.services import dashboard_service

router = APIRouter(
    prefix="/admin", tags=["后台-看板"], dependencies=[Depends(require_admin)],
)


@router.get("/dashboard")
def dashboard(
    batch_id: Optional[int] = Query(default=None),
    room_type: Optional[str] = Query(default=None),
    floor: Optional[int] = Query(default=None),
    claimer_name: Optional[str] = Query(default=None),
    keyword: Optional[str] = Query(default=None),
    db=Depends(get_db),
):
    data = dashboard_service.dashboard(
        db, batch_id, room_type, floor, claimer_name, keyword,
    )
    return envelope(data=data)


@router.get("/records/recheck")
def recheck_records(
    batch_id: Optional[int] = Query(default=None),
    room_id: Optional[int] = Query(default=None),
    page=Depends(pagination), db=Depends(get_db),
):
    data = dashboard_service.recheck_records(
        db, batch_id, room_id, page.page, page.page_size,
    )
    return envelope(data=data)


@router.get("/records")
def admin_records(
    batch_id: Optional[int] = Query(default=None),
    room_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    is_damaged: Optional[int] = Query(default=None),
    photographer_name: Optional[str] = Query(default=None),
    include_deleted: int = Query(default=0),
    page=Depends(pagination), db=Depends(get_db),
):
    data = dashboard_service.admin_records(
        db, batch_id, room_id, status, is_damaged, photographer_name,
        bool(include_deleted), page.page, page.page_size,
    )
    return envelope(data=data)
