# -*- coding: utf-8 -*-
"""识别上传与手动/无码登记（api-contract 8.1~8.3，multipart）。"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.core.deps import get_db
from app.core.response import envelope
from app.services import recognition_service

router = APIRouter(tags=["识别与记录"])


def _read_file(file: UploadFile) -> bytes:
    """同步端点读取 UploadFile 字节流（底层 SpooledTemporaryFile 同步读取）。"""
    return file.file.read()


@router.post("/recognition/upload")
def upload(
    file: UploadFile = File(...),
    room_id: int = Form(...),
    photographer_role: str = Form(...),
    photographer_name: str = Form(...),
    batch_id: Optional[int] = Form(default=None),
    db=Depends(get_db),
):
    """8.1 上传识别（绿/黄/橙总入口）。"""
    data = _read_file(file)
    result = recognition_service.upload_recognition(
        db, data, file.filename, file.content_type,
        room_id, batch_id, photographer_role, photographer_name,
    )
    return envelope(data=result)


@router.post("/records/manual")
def create_manual(
    file: UploadFile = File(...),
    room_id: int = Form(...),
    photographer_role: str = Form(...),
    photographer_name: str = Form(...),
    asset_no: str = Form(...),
    retry_count: int = Form(default=0),
    batch_id: Optional[int] = Form(default=None),
    asset_type: Optional[str] = Form(default=None),
    asset_name: Optional[str] = Form(default=None),
    brand: Optional[str] = Form(default=None),
    sku: Optional[str] = Form(default=None),
    db=Depends(get_db),
):
    """8.2 橙分支手动输入编号建记录。"""
    data = _read_file(file)
    result = recognition_service.create_manual(
        db, data, file.filename, file.content_type,
        room_id, batch_id, photographer_role, photographer_name,
        asset_no, retry_count, asset_type, asset_name, brand, sku,
    )
    return envelope(data=result)


@router.post("/records/no-code")
def create_no_code(
    file: UploadFile = File(...),
    room_id: int = Form(...),
    photographer_role: str = Form(...),
    photographer_name: str = Form(...),
    asset_type: str = Form(...),
    asset_name: str = Form(...),
    batch_id: Optional[int] = Form(default=None),
    brand: Optional[str] = Form(default=None),
    sku: Optional[str] = Form(default=None),
    is_damaged: int = Form(default=0),
    damage_desc: Optional[str] = Form(default=None),
    damage_files: List[UploadFile] = File(default=[]),
    db=Depends(get_db),
):
    """8.3 无码登记（损坏时描述+损坏照片条件必填）。"""
    data = _read_file(file)
    damage_blobs = [
        (_read_file(f), f.filename, f.content_type) for f in damage_files
    ]
    record = recognition_service.create_no_code(
        db, data, file.filename, file.content_type,
        room_id, batch_id, photographer_role, photographer_name,
        asset_type, asset_name, brand, sku,
        bool(is_damaged), damage_desc, damage_blobs,
    )
    from app.services.serializers import record_to_dict
    return envelope(data=record_to_dict(record))
