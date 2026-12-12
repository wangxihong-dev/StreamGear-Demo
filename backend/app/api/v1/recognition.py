# -*- coding: utf-8 -*-
"""识别上传与手动/无码登记（api-contract 8.1~8.3，multipart）。"""
from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from anyio import CapacityLimiter, fail_after, to_thread
from fastapi import Request
from app.core.config import UPLOAD_MAX_BYTES, get_settings
from app.core.response import BusinessError, param_error

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.core.deps import get_db
from app.core.response import envelope
from app.services import recognition_service

router = APIRouter(tags=["识别与记录"])


def _read_file(file: UploadFile) -> bytes:
    """同步端点读取 UploadFile 字节流（底层 SpooledTemporaryFile 同步读取）。"""
    if file.size is not None and file.size > UPLOAD_MAX_BYTES:
        raise BusinessError(4130, "照片过大，请压缩后重传")
    data = file.file.read(UPLOAD_MAX_BYTES + 1)
    if len(data) > UPLOAD_MAX_BYTES:
        raise BusinessError(4130, "照片过大，请压缩后重传")
    return data


@router.post("/recognition/upload")
async def upload(
    request: Request,
    file: UploadFile = File(...),
    room_id: int = Form(...),
    photographer_role: str = Form(...),
    photographer_name: str = Form(...),
    batch_id: Optional[int] = Form(default=None),
    db=Depends(get_db),
):
    """8.1 上传识别（绿/黄/橙总入口）。"""
    # Wait before decoding images or borrowing SQL connections / worker threads.
    if not hasattr(request.app.state, "recognition_slots"):
        request.app.state.recognition_slots = CapacityLimiter(get_settings().OCR_ACTIVE_UPLOADS)
    slots = request.app.state.recognition_slots
    if slots.statistics().tasks_waiting >= 64:
        raise BusinessError(5031, "识别排队已满，请保留照片稍后重试")
    try:
        with fail_after(110):
            await slots.acquire()
    except TimeoutError:
        raise BusinessError(5031, "识别排队超时，请重试")
    try:
        def process():
            return recognition_service.upload_recognition(
                db, _read_file(file), file.filename, file.content_type,
                room_id, batch_id, photographer_role, photographer_name,
            )
        return envelope(data=await to_thread.run_sync(process))
    finally:
        slots.release()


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
async def create_no_code(
    request: Request,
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
    request_id: Optional[UUID] = Form(default=None),
    damage_files: List[UploadFile] = File(default=[]),
    db=Depends(get_db),
):
    """8.3 无码登记（损坏时描述+损坏照片条件必填）。"""
    if not hasattr(request.app.state, "no_code_slots"):
        request.app.state.no_code_slots = CapacityLimiter(4)

    def register():
        data = _read_file(file)
        if len(damage_files) > 6:
            raise param_error("最多上传 6 张损坏照片")
        if sum(f.size or 0 for f in damage_files) + len(data) > UPLOAD_MAX_BYTES:
            raise BusinessError(4130, "本次照片合计超过 12MB，请压缩后重试")
        damage_blobs = [
            (_read_file(f), f.filename, f.content_type) for f in damage_files
        ]
        record = recognition_service.create_no_code(
            db, data, file.filename, file.content_type,
            room_id, batch_id, photographer_role, photographer_name,
            asset_type, asset_name, brand, sku,
            bool(is_damaged), damage_desc, damage_blobs, request_id=request_id,
        )
        from app.services.serializers import record_to_dict
        return envelope(data=record_to_dict(record))
    return await to_thread.run_sync(register, limiter=request.app.state.no_code_slots)
