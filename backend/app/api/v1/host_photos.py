# -*- coding: utf-8 -*-
"""H5 主机照片上传：独立入口，不进入资产识别或普通记录接口。"""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile
from anyio import CapacityLimiter, to_thread
from fastapi import Request
from sqlalchemy.orm import Session

from app.core.config import UPLOAD_MAX_BYTES
from app.core.response import envelope
from app.db.session import get_db
from app.schemas.record import RecordDeleteBody
from app.services import host_photo_service

router = APIRouter(prefix="/host-photos", tags=["host-photos"])


@router.post("/upload")
async def upload_host_photo(
    request: Request,
    room_id: int = Form(...),
    photographer_role: str = Form(...),
    photographer_name: str = Form(...),
    batch_id: int | None = Form(default=None),
    request_id: UUID | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not hasattr(request.app.state, "host_photo_slots"):
        request.app.state.host_photo_slots = CapacityLimiter(2)
    def store():
        data = file.file.read(UPLOAD_MAX_BYTES + 1)
        return host_photo_service.upload_host_photo(
            db, batch_id, room_id, photographer_role, photographer_name,
            data, file.filename, file.content_type, request_id=request_id,
        )
    return envelope(data=await to_thread.run_sync(store, limiter=request.app.state.host_photo_slots))


@router.delete("/{photo_id}")
def delete_host_photo(photo_id: int, body: RecordDeleteBody, db: Session = Depends(get_db)):
    return envelope(data=host_photo_service.delete_host_photo(db, photo_id, body.operator_name))
