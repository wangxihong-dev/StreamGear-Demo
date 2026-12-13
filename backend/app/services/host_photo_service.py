# -*- coding: utf-8 -*-
"""主机专用照片：完整性校验、独立落库与存储；不生成资产编码。"""
from __future__ import annotations

import hashlib
import logging
from uuid import UUID
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.response import BusinessError, forbidden, not_found, status_not_allowed
from app.db.models.host_photo import HostPhoto
from PIL import Image
from app.repositories import host_photo_repo, room_repo
from app.services import batch_service, permission_service, storage_service
from app.services.serializers import photo_url

logger = logging.getLogger(__name__)


def photo_to_dict(photo: HostPhoto) -> dict:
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
    request_id: UUID | None = None,
) -> dict:
    batch = batch_service.resolve_batch_for_upload(db, photographer_role, batch_id)
    room = room_repo.get_by_id(db, room_id)
    if room is None:
        raise not_found("房间不存在")
    permission_service.assert_room_photograph(
        db, batch, room, photographer_role, photographer_name
    )
    storage_service.validate_image_upload(len(data), filename, content_type)
    key = None
    if request_id:
        key = hashlib.sha256(f"{batch.batch_id}:{room_id}:{photographer_role}:{photographer_name}:{request_id}".encode()).hexdigest()
        find_existing = select(HostPhoto).where(HostPhoto.submission_key == key)
        existing = db.scalar(find_existing)
        if existing is not None:
            return photo_to_dict(existing)
    temp_path = None
    try:
        try:
            temp_path, preview, file_uuid = storage_service.save_host_original(data)
        except (ValueError, OSError, Image.DecompressionBombError) as exc:
            raise BusinessError(4000, "无法读取主机照片，请选择清晰的 JPG 或 PNG 照片") from exc
        photo = HostPhoto(
            batch_id=batch.batch_id,
            room_id=room.room_id,
            photographer_role=photographer_role,
            photographer_name=photographer_name,
            submission_key=key,
            photo_path="",
            thumb_path=None,
            shot_at=datetime.now(),
        )
        try:
            host_photo_repo.add(db, photo)
        except IntegrityError:
            db.rollback()
            if key:
                existing = db.scalar(find_existing)
                if existing is not None:
                    return photo_to_dict(existing)
            raise
        stem = (
            f"hosts/{batch.batch_date.strftime('%Y%m%d')}/{room.room_id}/"
            f"{photo.host_photo_id}_{file_uuid}"
        )
        original_path = stem + temp_path.suffix
        thumb_path = stem + "_thumb.jpg"
        photo.photo_path = original_path
        photo.thumb_path = thumb_path
        try:
            storage_service.finalize_host_photo(
                temp_path, preview, batch.batch_date, room.room_id,
                photo.host_photo_id, file_uuid,
            )
            db.commit()
        except Exception:
            db.rollback()
            storage_service.delete_files([original_path, thumb_path])
            raise
        return photo_to_dict(photo)
    finally:
        storage_service.cleanup_temp(temp_path)


def delete_host_photo(db: Session, photo_id: int, operator_name: str) -> dict:
    photo = host_photo_repo.get_by_id(db, photo_id, lock=True)
    if photo is None:
        raise not_found("主机照片不存在或已删除")
    batch = batch_service.require_batch(db, photo.batch_id)
    batch_service.require_open(batch)
    if photo.photographer_name != operator_name:
        raise forbidden("只能删除本人拍摄的主机照片")
    if batch.batch_date != date.today():
        raise status_not_allowed("只能删除当天盘点的主机照片")
    paths = [path for path in (photo.photo_path, photo.thumb_path) if path]
    db.delete(photo)
    db.commit()
    storage_service.delete_files(paths)
    return {"host_photo_id": photo_id}
