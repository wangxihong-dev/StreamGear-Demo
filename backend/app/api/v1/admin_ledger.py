# -*- coding: utf-8 -*-
"""20.1 台账跨批次搜索 / 20.2 设备历史轨迹（F-22，均需 admin）。"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_db, pagination, require_admin
from app.core.response import envelope
from app.services import ledger_service

router = APIRouter(
    prefix="/admin/ledger",
    tags=["后台-台账"],
    dependencies=[Depends(require_admin)],
)


@router.get("/search")
def ledger_search(
    keyword: str = Query(..., description="编号或名称关键字，trim 后 ≥1 字符"),
    batch_id: Optional[int] = Query(default=None, description="仅用于无码结果范围，缺省当天集中盘点"),
    page=Depends(pagination),
    db=Depends(get_db),
):
    """有码跨批次按编号分组取最新；无码仅当前批次。"""
    data = ledger_service.search(
        db, keyword, batch_id, page.page, page.page_size
    )
    return envelope(data=data)


@router.get("/history")
def ledger_history(
    asset_no: str = Query(..., description="资产编号；空/无码 4000"),
    db=Depends(get_db),
):
    """按编号聚合各批次全部有效记录，时间倒序。"""
    data = ledger_service.history(db, asset_no)
    return envelope(data=data)
