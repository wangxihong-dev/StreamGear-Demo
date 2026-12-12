# -*- coding: utf-8 -*-
"""批次接口（api-contract 4.1、4.2、4.4、4.10、4.11）；4.3 结束在 admin.py；4.5~4.9 在 admin_batches.py。"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.core.deps import Pagination, get_db, pagination
from app.core.response import envelope
from app.schemas.batch import FullZoneCreateBody
from app.services import batch_service
from app.services.serializers import batch_to_dict

router = APIRouter(prefix="/batches", tags=["批次"])


@router.get("/current")
def current_batch(
    batch_type: str = Query(default="full_zone"),
    db=Depends(get_db),
):
    """4.1 查询当前批次（daily 不存在返回 data=null）。"""
    if batch_type not in ("full_zone", "daily"):
        from app.core.response import param_error
        raise param_error("batch_type 只能为 full_zone 或 daily")
    batch = batch_service.get_current(db, batch_type)
    return envelope(data=batch_to_dict(batch) if batch else None)


@router.post("/full-zone/today")
def create_full_zone_today(body: FullZoneCreateBody, db=Depends(get_db)):
    """4.2 一键创建当天集中盘点批次（幂等）。"""
    batch = batch_service.create_full_zone_today(db, body.created_by_name)
    return envelope(data=batch_to_dict(batch))


@router.get("")
def list_batches(
    batch_type: Optional[str] = Query(default=None),
    page: Pagination = Depends(pagination),
    db=Depends(get_db),
):
    """4.4 历史批次列表（日期倒序）。"""
    rows, total = batch_service.list_history(
        db, batch_type, page.page, page.page_size
    )
    return envelope(data={
        "page": page.page,
        "page_size": page.page_size,
        "total": total,
        "items": [batch_to_dict(b) for b in rows],
    })


@router.get("/{batch_id}")
def batch_detail(batch_id: int, db=Depends(get_db)):
    """4.10 批次详情（H5 只读；软删/不存在 4040）。"""
    batch = batch_service.get_detail(db, batch_id)
    return envelope(data=batch_to_dict(batch))
