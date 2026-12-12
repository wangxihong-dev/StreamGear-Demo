# -*- coding: utf-8 -*-
"""
上传识别与建记录事务（api-contract 8.1~8.3、architecture 5.3）。

事务边界（严格）：
1. 字节流 → 写 uploads/.tmp；
2. 识别（30s 超时，超时/异常删临时文件，不建记录）；
3. 橙分支：不建记录、删临时文件；
4. 绿/黄：同事务插记录拿 id、定最终路径 → 提交后 os.replace 原子移动；
   409 同房间硬拦截不建记录、删临时文件；
5. 任何移动失败：补偿删除记录并清理临时文件，返回 5000。
"""
from __future__ import annotations

import logging
import hashlib
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import UPLOAD_MAX_BYTES, get_settings
from app.core.response import (
    BusinessError,
    CODE_RECOGNIZE_TIMEOUT,
    CODE_UNSUPPORTED_MEDIA,
    duplicate_record,
    param_error,
)
from app.db.models.device_record import DeviceRecord
from app.db.models.stocktake import Stocktake
from app.db.models.room import Room
from app.recognition.engine import get_engine
from app.recognition.pipeline import recognize_image
from app.services import (
    batch_service,
    dedup_service,
    dict_service,
    permission_service,
    storage_service,
)
from app.services.serializers import record_to_dict

logger = logging.getLogger(__name__)

# 识别线程池（同步端点已在 anyio 线程池中，这里再用独立线程池实现 30s 超时）
_recog_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="recog")

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def validate_image(data: bytes, filename: Optional[str], content_type: Optional[str]) -> None:
    """大小/格式校验（4130/4150）——统一委托 storage_service，单一口径。"""
    storage_service.validate_image_upload(len(data), filename, content_type)


def _recognize(image: Image.Image) -> dict:
    """在受限时长的线程内执行识别，超时 5040。"""
    engine = get_engine()
    engine.require_ready()
    settings = get_settings()
    future = _recog_pool.submit(
        recognize_image,
        image,
        engine,
        settings.OCR_GREEN_MIN_SCORE,
        settings.OCR_YELLOW_MIN_SCORE,
    )
    try:
        payload = future.result(timeout=settings.RECOGNIZE_TIMEOUT_SECONDS)
    except FutureTimeout:
        future.cancel()
        raise BusinessError(CODE_RECOGNIZE_TIMEOUT, "识别超时，请重试")
    # RecognitionPayload 是 dataclass，to_dict 统一转 dict
    return payload.to_dict()


def _build_record(
    batch: Stocktake,
    room: Room,
    role: str,
    photographer_name: str,
    *,
    asset_no: Optional[str],
    asset_type: str,
    asset_name: str,
    brand: Optional[str],
    sku: Optional[str],
    code_type: str,
    confidence: str,
    status: str,
    ocr_raw_text: Optional[str],
    retry_count: int = 0,
) -> DeviceRecord:
    """构造记录（冗余房间字段在建记录时快照）。"""
    return DeviceRecord(
        batch_id=batch.batch_id,
        batch_type=batch.batch_type,
        room_id=room.room_id,
        room_no=room.room_no,
        room_type=room.room_type,
        floor=room.floor,
        claim_type="zone" if role == "tech" else "self",
        photographer_role=role,
        photographer_name=photographer_name,
        asset_no=asset_no or None,
        asset_type=asset_type or "",
        asset_name=asset_name or "",
        brand=brand or None,
        sku=sku or None,
        code_type=code_type,
        confidence=confidence,
        status=status,
        is_damaged=0,
        need_recheck=0,
        tag_photo_path="",  # 占位，flush 拿到 id 后回填最终路径
        tag_thumb_path=None,
        ocr_raw_text=ocr_raw_text,
        retry_count=retry_count,
        is_deleted=0,
        shot_at=datetime.now(),
    )


def _persist_and_finalize(
    db: Session,
    record: DeviceRecord,
    batch: Stocktake,
    room: Room,
    temp_path: Path,
    image: Image.Image,
    file_uuid: str,
    damage_temp_paths: Optional[list[Path]] = None,
) -> DeviceRecord:
    """插记录 → 提交 → 原子移动文件；移动失败补偿删除记录。"""
    db.add(record)
    db.flush()
    tag_rel = f"{batch.batch_date.strftime('%Y%m%d')}/{room.room_id}/{record.record_id}_{file_uuid}.jpg"
    thumb_rel = tag_rel.replace(".jpg", "_thumb.jpg")
    record.tag_photo_path = tag_rel
    record.tag_thumb_path = thumb_rel

    dmg_photo_rels: list[str] = []
    dmg_thumb_rels: list[str] = []
    if damage_temp_paths:
        for idx in range(1, len(damage_temp_paths) + 1):
            base = f"{batch.batch_date.strftime('%Y%m%d')}/{room.room_id}/{record.record_id}_{file_uuid}_dmg{idx}"
            dmg_photo_rels.append(f"{base}.jpg")
            dmg_thumb_rels.append(f"{base}_thumb.jpg")
        record.damage_photo_paths = dmg_photo_rels
        record.damage_thumb_paths = dmg_thumb_rels

    try:
        storage_service.finalize_tag_photo(
            temp_path, image, batch.batch_date, room.room_id,
            record.record_id, file_uuid,
        )
        if damage_temp_paths:
            storage_service.finalize_damage_files(
                damage_temp_paths, batch.batch_date, room.room_id,
                record.record_id, file_uuid,
            )
    except OSError:
        logger.exception("照片移动失败，补偿删除记录 %s", record.record_id)
        storage_service.cleanup_temp(temp_path)
        storage_service.cleanup_temp_many(damage_temp_paths or [])
        storage_service.delete_files([tag_rel, *dmg_photo_rels])
        db.rollback()
        raise BusinessError(5000, "照片保存失败，请重试")
    db.commit()
    return record


def _upload_response(record: DeviceRecord, current_room_name: str,
                     recognition: dict, duplicate: Optional[dict],
                     cross_batch_warning: bool, branch: str) -> dict:
    return {
        "branch": branch,
        "recognition": recognition,
        "record": record_to_dict(record, current_room_name),
        "duplicate": duplicate,
        "cross_batch_warning": cross_batch_warning,
    }


def _apply_dedup_to_record(db: Session, record: DeviceRecord) -> Tuple[Optional[dict], bool]:
    """绿/手动建记录前查重，写 duplicate_* 字段，返回 (DuplicateInfo, cross_batch_warning)。"""
    result = dedup_service.check(
        db, record.batch_id, record.room_id, record.asset_no or ""
    )
    if result.level == "same_room":
        raise duplicate_record(
            message="该设备在本房间已拍过",
            data={"level": "same_room", "existing": dedup_service.existing_brief(result)},
        )
    if result.level == "cross_room":
        record.status = "duplicate_code"
        record.duplicate_ref_room = result.ref_room.room_name if result.ref_room else None
        record.duplicate_ref_record_id = result.ref.record_id
        return dedup_service.duplicate_info(result), False
    if result.level == "cross_batch":
        return dedup_service.duplicate_info(result), True
    return None, False


# ---------------- 8.1 上传识别 ----------------
def upload_recognition(
    db: Session,
    data: bytes,
    filename: Optional[str],
    content_type: Optional[str],
    room_id: int,
    batch_id: Optional[int],
    role: str,
    name: str,
) -> dict:
    validate_image(data, filename, content_type)

    room = _get_room(db, room_id)
    batch = batch_service.resolve_batch_for_upload(db, role, batch_id)
    permission_service.assert_room_photograph(db, batch, room, role, name)

    # 先落临时文件（识别前），任何后续异常都要清理
    try:
        temp_path, image, file_uuid = storage_service.save_temp(data)
    except Exception:
        # 无法识别的图像格式 → 4150
        raise BusinessError(CODE_UNSUPPORTED_MEDIA, "仅支持 jpg/png 照片")

    try:
        recognition = _recognize(image)
    except BusinessError:
        storage_service.cleanup_temp(temp_path)
        raise
    except Exception:
        logger.exception("识别失败")
        storage_service.cleanup_temp(temp_path)
        raise BusinessError(5000, "识别失败，请重试")

    branch = recognition.get("branch")
    if branch == "orange":
        # 橙：不建记录、不留文件
        storage_service.cleanup_temp(temp_path)
        return {
            "branch": "orange",
            "recognition": recognition,
            "record": None,
            "duplicate": None,
            "cross_batch_warning": False,
        }

    if branch == "yellow":
        # 黄：建 uncertain 草稿（不查重）
        record = _build_record(
            batch, room, role, name,
            asset_no=dedup_service.normalize_asset_no(recognition.get("asset_no") or ""),
            asset_type=recognition.get("asset_type") or "",
            asset_name=recognition.get("asset_name") or "",
            brand=recognition.get("brand"),
            sku=recognition.get("sku"),
            code_type=recognition.get("code_type") or "ocr",
            confidence="medium",
            status="uncertain",
            ocr_raw_text=recognition.get("ocr_raw_text"),
        )
        record = _persist_and_finalize(db, record, batch, room, temp_path, image, file_uuid)
        return _upload_response(record, room.room_name, recognition, None, False, "yellow")

    # 绿：查重 → 建记录（normal / duplicate_code）
    record = _build_record(
        batch, room, role, name,
        asset_no=dedup_service.normalize_asset_no(recognition.get("asset_no") or ""),
        asset_type=recognition.get("asset_type") or "",
        asset_name=recognition.get("asset_name") or "",
        brand=recognition.get("brand"),
        sku=recognition.get("sku"),
        code_type=recognition.get("code_type") or "ocr",
        confidence="high",
        status="normal",
        ocr_raw_text=recognition.get("ocr_raw_text"),
    )
    try:
        duplicate, cross_warning = _apply_dedup_to_record(db, record)
    except BusinessError:
        # 同房间硬拦截：不建记录、删临时文件
        storage_service.cleanup_temp(temp_path)
        raise
    try:
        record = _persist_and_finalize(db, record, batch, room, temp_path, image, file_uuid)
    except Exception:
        storage_service.cleanup_temp(temp_path)
        raise
    return _upload_response(record, room.room_name, recognition, duplicate, cross_warning, "green")


# ---------------- 8.2 手动建记录 ----------------
def create_manual(
    db: Session,
    data: bytes,
    filename: Optional[str],
    content_type: Optional[str],
    room_id: int,
    batch_id: Optional[int],
    role: str,
    name: str,
    asset_no: str,
    retry_count: int,
    asset_type: Optional[str],
    asset_name: Optional[str],
    brand: Optional[str],
    sku: Optional[str],
) -> dict:
    validate_image(data, filename, content_type)
    room = _get_room(db, room_id)
    batch = batch_service.resolve_batch_for_upload(db, role, batch_id)
    permission_service.assert_room_photograph(db, batch, room, role, name)
    no = dedup_service.normalize_asset_no(asset_no)
    if not no:
        raise param_error("资产编号不能为空")

    try:
        temp_path, image, file_uuid = storage_service.save_temp(data)
    except Exception:
        raise BusinessError(CODE_UNSUPPORTED_MEDIA, "仅支持 jpg/png 照片")

    recognition = {
        "asset_no": no,
        "code_type": "manual",
        "confidence": "manual",
        "asset_type": asset_type or "",
        "asset_name": asset_name or "",
        "brand": brand or "",
        "sku": sku or "",
        "ocr_raw_text": "",
        "branch": "green",
        "suspect_positions": [],
    }
    record = _build_record(
        batch, room, role, name,
        asset_no=no,
        asset_type=asset_type or "",
        asset_name=asset_name or "",
        brand=brand,
        sku=sku,
        code_type="manual",
        confidence="manual",
        status="normal",
        ocr_raw_text=None,
        retry_count=max(0, retry_count),
    )
    try:
        duplicate, cross_warning = _apply_dedup_to_record(db, record)
    except BusinessError:
        storage_service.cleanup_temp(temp_path)
        raise
    try:
        record = _persist_and_finalize(db, record, batch, room, temp_path, image, file_uuid)
    except Exception:
        storage_service.cleanup_temp(temp_path)
        raise
    return _upload_response(record, room.room_name, recognition, duplicate, cross_warning, "green")


# ---------------- 8.3 无码登记 ----------------
def create_no_code(
    db: Session,
    data: bytes,
    filename: Optional[str],
    content_type: Optional[str],
    room_id: int,
    batch_id: Optional[int],
    role: str,
    name: str,
    asset_type: str,
    asset_name: str,
    brand: Optional[str],
    sku: Optional[str],
    is_damaged: bool,
    damage_desc: Optional[str],
    damage_files: list[tuple[bytes, str | None, str | None]],
    request_id: UUID | None = None,
) -> DeviceRecord:
    """三必填：设备照片、类型、名称；损坏时描述+损坏照片条件必填。"""
    validate_image(data, filename, content_type)
    if not (asset_type or "").strip():
        raise param_error("请选择资产类型")
    if not (asset_name or "").strip():
        raise param_error("请填写资产名称")
    if is_damaged:
        if not (damage_desc or "").strip():
            raise param_error("损坏设备请填写损坏描述")
        if not damage_files:
            raise param_error("损坏设备需上传损坏照片")

    room = _get_room(db, room_id)
    batch = batch_service.resolve_batch_for_upload(db, role, batch_id)
    permission_service.assert_room_photograph(db, batch, room, role, name)

    key = None
    if request_id:
        key = hashlib.sha256(f"{batch.batch_id}:{room_id}:{role}:{name}:{request_id}".encode()).hexdigest()
        existing = db.scalar(select(DeviceRecord).where(DeviceRecord.submission_key == key))
        if existing is not None:
            return existing

    # 类型字典自动沉淀（user 项）
    type_name = asset_type.strip()
    dict_item = dict_service.get_or_create_type(db, type_name, name)
    if dict_item.enabled != 1:
        raise param_error("该类型已停用，请联系管理员")

    # 先落损坏照片临时文件（失败时不会留下主照片临时文件）
    damage_temp_paths: list[Path] = []
    for blob, dmg_filename, dmg_content_type in damage_files:
        try:
            validate_image(blob, dmg_filename, dmg_content_type)
            damage_temp_paths.append(storage_service.save_temp_bytes(blob))
        except Exception:
            storage_service.cleanup_temp_many(damage_temp_paths)
            raise BusinessError(CODE_UNSUPPORTED_MEDIA, "损坏照片仅支持 jpg/png")

    try:
        temp_path, image, file_uuid = storage_service.save_temp(data)
    except Exception:
        storage_service.cleanup_temp_many(damage_temp_paths)
        raise BusinessError(CODE_UNSUPPORTED_MEDIA, "仅支持 jpg/png 照片")

    record = _build_record(
        batch, room, role, name,
        asset_no=None,
        asset_type=type_name,
        asset_name=asset_name.strip(),
        brand=brand,
        sku=sku,
        code_type="none",
        confidence="manual",
        status="no_code",
        ocr_raw_text=None,
    )
    record.submission_key = key
    if is_damaged:
        record.is_damaged = 1
        record.damage_desc = damage_desc.strip()
    try:
        record = _persist_and_finalize(
            db, record, batch, room, temp_path, image, file_uuid,
            damage_temp_paths=damage_temp_paths,
        )
    except IntegrityError:
        db.rollback()
        storage_service.cleanup_temp(temp_path)
        storage_service.cleanup_temp_many(damage_temp_paths)
        if key:
            existing = db.scalar(select(DeviceRecord).where(DeviceRecord.submission_key == key))
            if existing is not None:
                return existing
        raise
    except BusinessError:
        storage_service.cleanup_temp(temp_path)
        storage_service.cleanup_temp_many(damage_temp_paths)
        raise
    except Exception:
        storage_service.cleanup_temp(temp_path)
        storage_service.cleanup_temp_many(damage_temp_paths)
        raise
    return record


def _get_room(db: Session, room_id: int) -> Room:
    room = db.get(Room, room_id)
    if room is None:
        from app.core.response import not_found
        raise not_found("房间不存在")
    return room
