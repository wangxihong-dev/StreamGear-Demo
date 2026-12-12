# -*- coding: utf-8 -*-
"""PC 后台批次管理：创建、重开、删除。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_db, require_admin
from app.core.response import envelope
from app.schemas.batch_admin import BatchCreateRequest
from app.services import batch_service, serializers

router = APIRouter(
    prefix="/admin/batches",
    tags=["后台-批次"],
    dependencies=[Depends(require_admin)],
)
ADMIN_OPERATOR = "系统管理员"


@router.post("")
def create_batch(body: BatchCreateRequest, db=Depends(get_db)):
    batch = batch_service.create_batch_manual(
        db, body.batch_type, body.batch_date, body.batch_name, ADMIN_OPERATOR,
    )
    return envelope(data=serializers.batch_to_dict(batch))


@router.post("/{batch_id}/reopen")
def reopen_batch(batch_id: int, db=Depends(get_db)):
    batch = batch_service.reopen(db, batch_id)
    return envelope(data=serializers.batch_to_dict(batch))


@router.delete("/{batch_id}")
def delete_batch(
    batch_id: int,
    force: int = Query(default=0, description="=1 级联删除"),
    db=Depends(get_db),
):
    deleted_type = batch_service.delete_batch(db, batch_id, force, ADMIN_OPERATOR)
    return envelope(data={
        "batch_id": batch_id,
        "deleted": True,
        "deleted_type": deleted_type,
    })
