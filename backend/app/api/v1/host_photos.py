# -*- coding: utf-8 -*-
"""H5 主机照片上传：独立入口，不进入资产识别或普通记录接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.core.config import UPLOAD_MAX_BYTES
from app.core.response import envelope
from app.db.session import get_db
from app.services import host_photo_service

router = APIRouter(prefix="/host-photos", tags=["host-photos"])


@router.post("/upload")
async def upload_host_photo(
    room_id: int = Form(...),
    photographer_role: str = Form(...),
    photographer_name: str = Form(...),
    batch_id: int | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    data = await file.read(UPLOAD_MAX_BYTES + 1)
    result = host_photo_service.upload_host_photo(
        db, batch_id, room_id, photographer_role, photographer_name,
        data, file.filename, file.content_type,
    )
    return envelope(data=result)
