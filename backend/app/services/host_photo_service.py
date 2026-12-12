# -*- coding: utf-8 -*-
"""主机专用照片：完整性校验、独立落库与存储；不生成资产编码。"""
from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.response import BusinessError, not_found
from app.db.models.host_photo import HostPhoto
from app.recognition.host_validation import validate_host_photo
from app.repositories import host_photo_repo, room_repo
from app.services import batch_service, permission_service, storage_service
from app.services.serializers import photo_url

logger = logging.getLogger(__name__)


def _to_dict(photo: HostPhoto) -> dict:
    return {
        "host_photo_id": photo.host_photo_id,
        "batch_id": photo.batch_id,
        "room_id": photo.room_id,
        "photographer_role": photo.photographer_role,
        "photographer_name": photo.photographer_name,
        "photo_url": photo_url(photo.photo_path),
        "thumb_url": photo_url(photo.thumb_path),
        "shot_at": photo.shot_at.strftime("%Y-%m-%d %H:%M:%S"),
    }


def upload_host_photo(
    db: Session,
    batch_id: int | None,
    room_id: int,
    photographer_role: str,
    photographer_name: str,
    data: bytes,
    filename: str | None,
    content_type: str | None,
) -> dict:
    batch = batch_service.resolve_batch_for_upload(db, photographer_role, batch_id)
    room = room_repo.get_by_id(db, room_id)
    if room is None:
        raise not_found("房间不存在")
    permission_service.assert_room_photograph(
        db, batch, room, photographer_role, photographer_name
    )
    storage_service.validate_image_upload(len(data), filename, content_type)
    temp_path = None
    try:
        temp_path, image, file_uuid = storage_service.save_temp(data)
        validation = validate_host_photo(image)
        if not validation.ok:
            raise BusinessError(
                4000,
                "主机照片不完整，请完整拍摄条形码和序列号区域后重拍",
                data={"reason": validation.message},
            )
        photo = HostPhoto(
            batch_id=batch.batch_id,
            room_id=room.room_id,
            photographer_role=photographer_role,
            photographer_name=photographer_name,
            photo_path="",
            thumb_path=None,
            shot_at=datetime.now(),
        )
        host_photo_repo.add(db, photo)
        rel = (
            f"hosts/{batch.batch_date.strftime('%Y%m%d')}/{room.room_id}/"
            f"{photo.host_photo_id}_{file_uuid}.jpg"
        )
        photo.photo_path = rel
        photo.thumb_path = rel.replace(".jpg", "_thumb.jpg")
        db.commit()
        db.refresh(photo)
        try:
            storage_service.finalize_host_photo(
                temp_path, image, batch.batch_date, room.room_id,
                photo.host_photo_id, file_uuid,
            )
        except OSError:
            logger.exception("主机照片移动失败，补偿删除记录 %s", photo.host_photo_id)
            storage_service.cleanup_temp(temp_path)
            storage_service.delete_files([rel, photo.thumb_path])
            db.delete(photo)
            db.commit()
            raise BusinessError(5000, "主机照片保存失败，请重试")
        return _to_dict(photo)
    except Exception:
        storage_service.cleanup_temp(temp_path)
        raise
