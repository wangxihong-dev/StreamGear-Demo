# -*- coding: utf-8 -*-
"""19.1 异常待办工作台（F-21，admin）。"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_db, pagination, require_admin
from app.core.response import envelope
from app.services import todo_service

router = APIRouter(
    prefix="/admin/todos",
    tags=["后台-待办"],
    dependencies=[Depends(require_admin)],
)


@router.get("")
def list_todos(
    batch_id: Optional[int] = Query(default=None, description="缺省取当天集中盘点"),
    type: Optional[str] = Query(default=None, description="待办类型；不传只返 counts"),
    page=Depends(pagination),
    db=Depends(get_db),
):
    """六类待办聚合；type 不传只返 counts，传 type 返明细分页。"""
    data = todo_service.list_todos(
        db, batch_id, type, page.page, page.page_size
    )
    return envelope(data=data)
