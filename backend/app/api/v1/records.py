# -*- coding: utf-8 -*-
"""记录操作（api-contract 8.4 黄确认、8.6 编辑、8.7 损坏、8.8 软删除）。"""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.core.deps import get_db, get_optional_admin
from app.core.response import envelope
from app.schemas.record import (
    ConfirmBody,
    DamageCancelBody,
    RecordDeleteBody,
    RecordEditBody,
)
from app.services import record_service

router = APIRouter(prefix="/records", tags=["识别与记录"])


@router.post("/{record_id}/confirm")
def confirm_record(
    record_id: int,
    body: ConfirmBody,
    admin=Depends(get_optional_admin),
    db=Depends(get_db),
):
    """8.4 黄分支确认/修改（仅 uncertain 可调，成功后重新查重）。"""
    data = record_service.confirm_uncertain(db, record_id, body, admin is not None)
    return envelope(data=data)


@router.put("/{record_id}")
def edit_record(
    record_id: int,
    body: RecordEditBody,
    admin=Depends(get_optional_admin),
    db=Depends(get_db),
):
    """8.6 编辑记录（H5 当天本人；admin cookie 走 PC 分支）。"""
    data = record_service.edit_record(db, record_id, body, admin is not None)
    return envelope(data=data)


@router.post("/{record_id}/damage")
def mark_damage(
    record_id: int,
    operator_name: str = Form(...),
    damage_desc: str = Form(...),
    files: List[UploadFile] = File(...),
    admin=Depends(get_optional_admin),
    db=Depends(get_db),
):
    """8.7 标记损坏（multipart，描述+照片≥1，与 status 正交）。"""
    blobs = [(f.file.read(), f.filename, f.content_type) for f in files]
    data = record_service.mark_damaged(
        db, record_id, operator_name, damage_desc, blobs, admin is not None
    )
    return envelope(data=data)


@router.post("/{record_id}/damage/cancel")
def cancel_damage(
    record_id: int,
    body: DamageCancelBody,
    admin=Depends(get_optional_admin),
    db=Depends(get_db),
):
    """8.7 取消损坏（清字段、删磁盘损坏图）。"""
    data = record_service.cancel_damaged(db, record_id, body.operator_name, admin is not None)
    return envelope(data=data)


@router.delete("/{record_id}")
def delete_record(
    record_id: int,
    body: RecordDeleteBody,
    admin=Depends(get_optional_admin),
    db=Depends(get_db),
):
    """8.8 软删除误拍（不物理删、不删照片）。"""
    data = record_service.soft_delete(db, record_id, body.operator_name, admin is not None)
    return envelope(data=data)
