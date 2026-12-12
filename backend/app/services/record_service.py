# -*- coding: utf-8 -*-
"""记录业务（api-contract 8.4~8.8）。"""
from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.response import (
    BusinessError,
    CODE_UNSUPPORTED_MEDIA,
    batch_closed,
    duplicate_record,
    not_found,
    param_error,
    status_not_allowed,
)
from app.db.models.device_record import DeviceRecord
from app.db.models.room import Room
from app.services import (
    batch_service,
    dedup_service,
    dict_service,
    permission_service,
    storage_service,
)
from app.services.host_photo_service import photo_to_dict
from app.repositories import host_photo_repo, batch_repo, claim_repo, record_repo, room_repo
from app.services.serializers import record_to_dict, rel_from_photo_url


def _get_record(db: Session, record_id: int) -> DeviceRecord:
    record = record_repo.get_by_id(db, record_id)
    if record is None or record.is_deleted == 1:
        raise not_found("记录不存在或已删除")
    return record


def _room_name(db, record: DeviceRecord) -> Optional[str]:
    room = db.get(Room, record.room_id)
    return room.room_name if room else None


# ---------------- 8.4 黄确认 ----------------
def confirm_uncertain(db: Session, record_id: int, body, is_admin: bool) -> dict:
    record = _get_record(db, record_id)
    if record.status != "uncertain":
        raise status_not_allowed("只有待确认记录可以确认")
    batch = batch_service.require_batch(db, record.batch_id)
    permission_service.check_record_edit_permission(
        db, record, batch, body.photographer_name, is_admin
    )

    no = dedup_service.normalize_asset_no(body.asset_no)
    if not no:
        raise param_error("资产编号不能为空")

    result = dedup_service.check(db, record.batch_id, record.room_id, no, exclude_record_id=record.record_id)
    if result.level == "same_room":
        # 草稿保留 uncertain，用户可再改或软删除
        raise duplicate_record(
            message="该设备在本房间已拍过",
            data={"level": "same_room", "existing": dedup_service.existing_brief(result)},
        )
    record.asset_no = no
    record.code_type = "manual"
    record.confidence = "manual"
    duplicate = None
    cross_warning = False
    if result.level == "cross_room":
        record.status = "duplicate_code"
        record.duplicate_ref_room = result.ref_room.room_name if result.ref_room else None
        record.duplicate_ref_record_id = result.ref.record_id
        duplicate = dedup_service.duplicate_info(result)
    elif result.level == "cross_batch":
        record.status = "normal"
        record.duplicate_ref_room = None
        record.duplicate_ref_record_id = None
        duplicate = dedup_service.duplicate_info(result)
        cross_warning = True
    else:
        record.status = "normal"
        record.duplicate_ref_room = None
        record.duplicate_ref_record_id = None
    db.commit()
    db.refresh(record)
    data = record_to_dict(record, _room_name(db, record))
    data["duplicate"] = duplicate
    data["cross_batch_warning"] = cross_warning
    return data


# ---------------- 8.5 本房间列表与统计 ----------------
def room_records(
    db: Session,
    room_id: int,
    batch_id: Optional[int],
    role: str,
) -> dict:
    room = db.get(Room, room_id)
    if room is None:
        raise not_found("房间不存在")

    if batch_id is None or role == "store_manager":
        # 店长不传 batch_id：解析当天 daily；无则空清单
        daily = batch_service.get_current(db, "daily")
        if daily is None:
            return {
                "room_id": room_id,
                "batch_id": None,
                "room_name": room.room_name,
                "room_type": room.room_type,
                "total_count": 0,
                "uncertain_count": 0,
                "no_code_count": 0,
                "damaged_count": 0,
                "duplicate_count": 0,
                "recheck_count": 0,
                "submitted_at": None,
                "items": [],
            }
        batch_id = daily.batch_id

    records = record_repo.list_room_records_sorted(db, batch_id, room_id)
    stats = record_repo.count_room_stats(db, batch_id, room_id)
    submitted_at = record_repo.latest_submitted_at(db, batch_id, room_id)
    return {
        "room_id": room_id,
        "batch_id": batch_id,
        "room_name": room.room_name,
        "room_type": room.room_type,
        "total_count": stats["total_count"],
        "uncertain_count": stats["uncertain_count"],
        "no_code_count": stats["no_code_count"],
        "damaged_count": stats["damaged_count"],
        "duplicate_count": stats["duplicate_count"],
        "recheck_count": stats["recheck_count"],
        "submitted_at": submitted_at.strftime("%Y-%m-%d %H:%M:%S") if submitted_at else None,
        "host_photos": [photo_to_dict(p) for p in host_photo_repo.list_for_export(db, batch_id, [room_id])],
        "items": [record_to_dict(r, room.room_name) for r in records],
    }


# ---------------- 8.6 编辑记录 ----------------
def edit_record(db: Session, record_id: int, body, is_admin: bool) -> dict:
    record = _get_record(db, record_id)
    batch = batch_service.require_batch(db, record.batch_id)
    permission_service.check_record_edit_permission(
        db, record, batch, body.operator_name, is_admin
    )

    if body.asset_type is not None:
        value = body.asset_type.strip()
        record.asset_type = value
    if body.asset_name is not None:
        value = body.asset_name.strip()
        if not value:
            raise param_error("资产名称不能为空")
        record.asset_name = value
    if body.brand is not None:
        record.brand = body.brand.strip() or None
    if body.sku is not None:
        record.sku = body.sku.strip() or None

    duplicate = None
    cross_warning = False
    if body.asset_no is not None:
        no = dedup_service.normalize_asset_no(body.asset_no)
        if not no:
            raise param_error("资产编号不能为空")
        if no != (record.asset_no or ""):
            result = dedup_service.check(
                db, record.batch_id, record.room_id, no,
                exclude_record_id=record.record_id,
            )
            if result.level == "same_room":
                raise duplicate_record(
                    message="该设备在本房间已拍过",
                    data={"level": "same_room", "existing": dedup_service.existing_brief(result)},
                )
            record.asset_no = no
            record.code_type = "manual"
            record.confidence = "manual"
            if result.level == "cross_room":
                record.status = "duplicate_code"
                record.duplicate_ref_room = result.ref_room.room_name if result.ref_room else None
                record.duplicate_ref_record_id = result.ref.record_id
                duplicate = dedup_service.duplicate_info(result)
            elif result.level == "cross_batch":
                record.status = "normal"
                record.duplicate_ref_room = None
                record.duplicate_ref_record_id = None
                duplicate = dedup_service.duplicate_info(result)
                cross_warning = True
            else:
                record.status = "normal"
                record.duplicate_ref_room = None
                record.duplicate_ref_record_id = None

    db.commit()
    db.refresh(record)
    data = record_to_dict(record, _room_name(db, record))
    data["duplicate"] = duplicate
    data["cross_batch_warning"] = cross_warning
    return data


# ---------------- 8.7 损坏标记 / 取消 ----------------
def mark_damaged(
    db: Session,
    record_id: int,
    operator_name: str,
    damage_desc: str,
    blobs: list[tuple[bytes, Optional[str], Optional[str]]],
    is_admin: bool,
) -> dict:
    record = _get_record(db, record_id)
    batch = batch_service.require_batch(db, record.batch_id)
    permission_service.check_record_edit_permission(db, record, batch, operator_name, is_admin)
    if not (damage_desc or "").strip():
        raise param_error("请填写损坏描述")
    if not blobs:
        raise param_error("损坏需上传至少一张照片")

    # 校验并落临时文件
    temp_paths: list[Path] = []
    for data, filename, content_type in blobs:
        from app.services.recognition_service import validate_image
        validate_image(data, filename, content_type)
        try:
            temp_paths.append(storage_service.save_temp_bytes(data))
        except Exception:
            storage_service.cleanup_temp_many(temp_paths)
            raise BusinessError(4150, "损坏照片仅支持 jpg/png")

    # 记录已有 id：先移动文件到正式目录，再提交；DB 失败则清理文件
    file_uuid = uuid.uuid4().hex
    try:
        photos, thumbs = storage_service.finalize_damage_files(
            temp_paths, batch.batch_date, record.room_id, record.record_id, file_uuid
        )
    except OSError:
        storage_service.cleanup_temp_many(temp_paths)
        raise BusinessError(5000, "损坏照片保存失败，请重试")

    record.is_damaged = 1
    record.damage_desc = damage_desc.strip()
    record.damage_photo_paths = photos
    record.damage_thumb_paths = thumbs
    try:
        db.commit()
    except Exception:
        storage_service.delete_files(photos)
        raise
    db.refresh(record)
    return record_to_dict(record, _room_name(db, record))


def cancel_damaged(db: Session, record_id: int, operator_name: str, is_admin: bool) -> dict:
    record = _get_record(db, record_id)
    batch = batch_service.require_batch(db, record.batch_id)
    permission_service.check_record_edit_permission(db, record, batch, operator_name, is_admin)
    if record.is_damaged != 1:
        raise status_not_allowed("该记录未标记损坏")
    old_photos = record.damage_photo_paths
    record.is_damaged = 0
    record.damage_desc = None
    record.damage_photo_paths = None
    record.damage_thumb_paths = None
    db.commit()
    # 磁盘文件同步删除（DB 提交后删除，失败仅留垃圾文件不影响数据）
    storage_service.delete_files(old_photos)
    db.refresh(record)
    return record_to_dict(record, _room_name(db, record))


# ---------------- 8.8 软删除 ----------------
def soft_delete(db: Session, record_id: int, operator_name: str, is_admin: bool) -> dict:
    record = _get_record(db, record_id)
    batch = batch_service.require_batch(db, record.batch_id)
    permission_service.check_record_delete_permission(
        db, record, batch, operator_name, is_admin
    )
    record.is_deleted = 1
    record.deleted_by_name = operator_name
    record.deleted_at = datetime.now()  # DATETIME(6) 微秒精度
    db.commit()
    return {"record_id": record.record_id, "is_deleted": 1}


# ---------------- 18.1 后台手动新增（不走识别引擎，F-19） ----------------
DEFAULT_ADMIN_OPERATOR = "管理员"


def _resolve_manual_batch(db: Session, batch_id: Optional[int]):
    """18.1 目标批次解析：无批次且未传 → 4000（AT-106）；不存在/软删 → 4040；closed → 4230。"""
    if batch_id is None:
        if batch_repo.count_any_effective(db) == 0:
            raise param_error("当前还没有任何批次，请先创建批次")  # AT-106
        raise param_error("请选择目标批次")
    batch = batch_repo.get_by_id(db, batch_id)  # 默认只取有效批次
    if batch is None:
        raise not_found("批次不存在")
    if batch.status == "closed":
        raise batch_closed()
    return batch


def _manual_claim_snapshot(db: Session, batch, room) -> str:
    """后台补录快照：保留 zone/self 认领类型，不再保存任何颜色。"""
    active = claim_repo.get_active(db, batch.batch_id, room.room_id)
    if active is not None and active.claim_type == "zone":
        return "zone"
    return "self"


def _clean_or_raise_unsupported(paths: list[Path]) -> None:
    storage_service.cleanup_temp_many(paths)
    raise BusinessError(CODE_UNSUPPORTED_MEDIA, "损坏照片仅支持 jpg/png")


def admin_create_manual(db: Session, room_id: int, payload: dict) -> dict:
    """后台队长代录：JSON 纯文本 / multipart 带照片两种入参，复用 dedup 三级查重。"""
    room = room_repo.get_by_id(db, room_id)
    if room is None:
        raise not_found("房间不存在")

    content_kind = payload.get("content_kind", "multipart")
    batch = _resolve_manual_batch(db, payload.get("batch_id"))

    asset_type = (payload.get("asset_type") or "").strip()
    asset_name = (payload.get("asset_name") or "").strip()
    if not asset_type:
        raise param_error("请选择资产类型")
    if not asset_name:
        raise param_error("请填写资产名称")

    brand = payload.get("brand")
    brand = brand.strip() or None if brand else None
    sku = payload.get("sku")
    sku = sku.strip() or None if sku else None

    is_damaged = 1 if int(payload.get("is_damaged") or 0) == 1 else 0
    damage_desc = payload.get("damage_desc")
    if damage_desc is not None:
        damage_desc = damage_desc.strip() or None
    operator = (payload.get("operator_name") or "").strip() or DEFAULT_ADMIN_OPERATOR

    file_blob = payload.get("file")              # tuple(bytes, filename, content_type) 或 None
    damage_blobs = payload.get("damage_files") or []

    # JSON 纯文本不能携带照片：损坏标记须走 multipart
    if content_kind == "json" and is_damaged:
        raise param_error("损坏标记需上传照片，请改用 multipart")
    if is_damaged:
        if not damage_desc:
            raise param_error("损坏设备请填写损坏描述")
        if not damage_blobs:
            raise param_error("损坏设备需上传损坏照片")

    asset_no = dedup_service.normalize_asset_no(payload.get("asset_no"))
    has_no = bool(asset_no)

    # 类型字典自动沉淀（同 8.3，user 项）
    dict_item = dict_service.get_or_create_type(db, asset_type, operator)
    if dict_item.enabled != 1:
        raise param_error("该类型已停用，请联系管理员")

    claim_type = _manual_claim_snapshot(db, batch, room)
    code_type = "manual" if has_no else "none"
    status = "normal" if has_no else "no_code"

    record = DeviceRecord(
        batch_id=batch.batch_id,
        batch_type=batch.batch_type,
        room_id=room.room_id,
        room_no=room.room_no,
        room_type=room.room_type,
        floor=room.floor,
        claim_type=claim_type,
        photographer_role="tech",
        photographer_name=operator,
        asset_no=asset_no or None,
        asset_type=asset_type,
        asset_name=asset_name,
        brand=brand,
        sku=sku,
        code_type=code_type,
        confidence="manual",
        status=status,
        is_damaged=is_damaged,
        need_recheck=0,
        tag_photo_path="",  # 无照片占位；有照片 flush 拿到 id 后回填
        tag_thumb_path=None,
        damage_desc=damage_desc if is_damaged else None,
        ocr_raw_text=None,
        retry_count=0,
        is_deleted=0,
        shot_at=datetime.now(),
        # dup_handle_status 走模型默认 pending；submitted_at 不写
    )

    # 有编号复用三级查重（无码不参与）
    duplicate: Optional[dict] = None
    cross_warning = False
    if has_no:
        result = dedup_service.check(db, batch.batch_id, room.room_id, asset_no)
        if result.level == "same_room":
            raise duplicate_record(
                message="该设备在本房间已拍过",
                data={"level": "same_room", "existing": dedup_service.existing_brief(result)},
            )
        if result.level == "cross_room":
            record.status = "duplicate_code"
            record.duplicate_ref_room = result.ref_room.room_name if result.ref_room else None
            record.duplicate_ref_record_id = result.ref.record_id
            duplicate = dedup_service.duplicate_info(result)
        elif result.level == "cross_batch":
            duplicate = dedup_service.duplicate_info(result)
            cross_warning = True

    # 损坏照片先落临时文件
    damage_temp_paths: list[Path] = []
    for blob, dfn, dct in damage_blobs:
        storage_service.validate_image_upload(len(blob), dfn, dct)
        try:
            damage_temp_paths.append(storage_service.save_temp_bytes(blob))
        except Exception:
            _clean_or_raise_unsupported(damage_temp_paths)

    # 主照片（有编号为标签照、无码为设备照）F-19 可选
    main_temp: Optional[Path] = None
    main_image = None
    file_uuid: Optional[str] = None
    if file_blob is not None:
        bdata, bfn, bct = file_blob
        storage_service.validate_image_upload(len(bdata), bfn, bct)
        try:
            main_temp, main_image, file_uuid = storage_service.save_temp(bdata)
        except Exception:
            storage_service.cleanup_temp_many(damage_temp_paths)
            raise BusinessError(CODE_UNSUPPORTED_MEDIA, "仅支持 jpg/png 照片")
    # 损坏照片命名也需要一个稳定 uuid
    if file_uuid is None and is_damaged:
        file_uuid = uuid.uuid4().hex

    # 插记录 → flush 拿 id → 回填路径 → 提交
    db.add(record)
    try:
        db.flush()
        date_part = batch.batch_date.strftime("%Y%m%d")
        if main_temp is not None:
            tag_rel = f"{date_part}/{room.room_id}/{record.record_id}_{file_uuid}.jpg"
            record.tag_photo_path = tag_rel
            record.tag_thumb_path = tag_rel.replace(".jpg", "_thumb.jpg")
        if is_damaged:
            photos, thumbs = [], []
            for idx in range(1, len(damage_temp_paths) + 1):
                base = f"{date_part}/{room.room_id}/{record.record_id}_{file_uuid}_dmg{idx}"
                photos.append(f"{base}.jpg")
                thumbs.append(f"{base}_thumb.jpg")
            record.damage_photo_paths = photos
            record.damage_thumb_paths = thumbs
        db.commit()
    except Exception:
        storage_service.cleanup_temp(main_temp)
        storage_service.cleanup_temp_many(damage_temp_paths)
        raise

    db.refresh(record)
    # 提交后原子移动文件；移动失败补偿删除记录
    try:
        if main_temp is not None:
            storage_service.finalize_tag_photo(
                main_temp, main_image, batch.batch_date, room.room_id,
                record.record_id, file_uuid,
            )
        if damage_temp_paths:
            storage_service.finalize_damage_files(
                damage_temp_paths, batch.batch_date, room.room_id,
                record.record_id, file_uuid,
            )
    except OSError:
        storage_service.cleanup_temp(main_temp)
        storage_service.cleanup_temp_many(damage_temp_paths)
        db.delete(record)
        db.commit()
        raise BusinessError(5000, "照片保存失败，请重试")

    return {
        "record": record_to_dict(record, room.room_name),
        "duplicate": duplicate,
        "cross_batch_warning": cross_warning,
    }


# ---------------- 18.2 后台编辑补全（8.6 超集，F-20） ----------------
def _get_admin_record(db: Session, record_id: int) -> DeviceRecord:
    record = record_repo.get_by_id(db, record_id)
    if record is None or record.is_deleted == 1:
        raise not_found("记录不存在或已删除")  # 4040
    return record


def _apply_admin_text_and_dedup(
    db: Session, record: DeviceRecord, operator: str, payload: dict
) -> tuple[Optional[dict], bool]:
    """18.2 文本字段按"非 None 才更新"；改编号重新三级查重。"""
    duplicate: Optional[dict] = None
    cross_warning = False

    if payload.get("asset_type") is not None:
        type_name = payload["asset_type"].strip()
        if not type_name:
            raise param_error("请选择资产类型")
        item = dict_service.get_or_create_type(db, type_name, operator)
        if item.enabled != 1:
            raise param_error("该类型已停用，请联系管理员")
        record.asset_type = type_name
    if payload.get("asset_name") is not None:
        name = payload["asset_name"].strip()
        if not name:
            raise param_error("资产名称不能为空")
        record.asset_name = name
    if payload.get("brand") is not None:
        record.brand = payload["brand"].strip() or None
    if payload.get("sku") is not None:
        record.sku = payload["sku"].strip() or None

    if payload.get("asset_no") is not None:
        no = dedup_service.normalize_asset_no(payload["asset_no"])
        if not no:
            raise param_error("资产编号不能为空")
        if no != (record.asset_no or ""):
            result = dedup_service.check(
                db, record.batch_id, record.room_id, no,
                exclude_record_id=record.record_id,
            )
            if result.level == "same_room":
                raise duplicate_record(
                    message="该设备在本房间已拍过",
                    data={"level": "same_room", "existing": dedup_service.existing_brief(result)},
                )
            record.asset_no = no
            record.code_type = "manual"
            record.confidence = "manual"
            if result.level == "cross_room":
                record.status = "duplicate_code"
                record.duplicate_ref_room = result.ref_room.room_name if result.ref_room else None
                record.duplicate_ref_record_id = result.ref.record_id
                duplicate = dedup_service.duplicate_info(result)
            elif result.level == "cross_batch":
                record.status = "normal"
                record.duplicate_ref_room = None
                record.duplicate_ref_record_id = None
                duplicate = dedup_service.duplicate_info(result)
                cross_warning = True
            else:
                record.status = "normal"
                record.duplicate_ref_room = None
                record.duplicate_ref_record_id = None
    return duplicate, cross_warning


def admin_update(db: Session, record_id: int, payload: dict) -> dict:
    """后台编辑补全：文本 + 损坏照片最终集合 + 标签照补传/更换。"""
    record = _get_admin_record(db, record_id)
    batch = batch_service.require_batch(db, record.batch_id)
    batch_service.require_open(batch)  # closed → 4230

    operator = (payload.get("operator_name") or "").strip()
    if not operator:
        raise param_error("operator_name 不能为空")

    duplicate, cross_warning = _apply_admin_text_and_dedup(db, record, operator, payload)

    content_kind = payload.get("content_kind", "multipart")
    explicit_damaged = payload.get("is_damaged")
    target_damaged = (
        int(record.is_damaged or 0) if explicit_damaged is None
        else (1 if int(explicit_damaged) == 1 else 0)
    )
    damage_blobs = payload.get("damage_files") or []
    tag_blob = payload.get("tag_file")
    if damage_blobs and target_damaged != 1:
        raise param_error("取消损坏时不能上传损坏照片")

    # JSON 纯文本：由"未损坏"直接标记损坏（必然缺照片）必须改 multipart
    if content_kind == "json" and target_damaged == 1 and int(record.is_damaged or 0) == 0:
        raise param_error("损坏标记需上传照片，请改用 multipart")

    # 损坏照片先落临时文件 + 校验
    damage_temp_paths: list[Path] = []
    for blob, dfn, dct in damage_blobs:
        storage_service.validate_image_upload(len(blob), dfn, dct)
        try:
            damage_temp_paths.append(storage_service.save_temp_bytes(blob))
        except Exception:
            storage_service.cleanup_temp_many(damage_temp_paths)
            raise BusinessError(CODE_UNSUPPORTED_MEDIA, "损坏照片仅支持 jpg/png")

    # 标签/设备照（补传/更换）
    tag_temp: Optional[Path] = None
    tag_image = None
    if tag_blob is not None:
        bdata, bfn, bct = tag_blob
        storage_service.validate_image_upload(len(bdata), bfn, bct)
        try:
            tag_temp, tag_image, _ = storage_service.save_temp(bdata)
        except Exception:
            storage_service.cleanup_temp_many(damage_temp_paths)
            raise BusinessError(CODE_UNSUPPORTED_MEDIA, "仅支持 jpg/png 照片")

    # 计算损坏照片最终集合（保留集 + 新传）
    old_pairs = list(zip(
        list(record.damage_photo_paths or []),
        list(record.damage_thumb_paths or []),
    ))
    removed_photos: list[str] = []
    new_tag_rel: Optional[str] = None
    moved_damage_photos: list[str] = []

    if target_damaged == 0:
        kept_pairs: list[tuple] = []
        removed_photos = [p[0] for p in old_pairs]
        final_desc = None
    else:
        keep_urls = payload.get("keep_damage_urls")
        if keep_urls is None:
            kept_pairs = list(old_pairs)  # 字段缺省：全部保留
        else:
            keep_rels = {rel_from_photo_url(u) for u in keep_urls if u}
            kept_pairs = [p for p in old_pairs if p[0] in keep_rels]
        removed_photos = [p[0] for p in old_pairs if p not in kept_pairs]
        desc = payload.get("damage_desc")
        final_desc = desc.strip() if desc is not None else record.damage_desc
        if not final_desc:
            storage_service.cleanup_temp(tag_temp)
            storage_service.cleanup_temp_many(damage_temp_paths)
            raise param_error("损坏设备请填写损坏描述")
        if len(kept_pairs) + len(damage_temp_paths) < 1:
            storage_service.cleanup_temp(tag_temp)
            storage_service.cleanup_temp_many(damage_temp_paths)
            raise param_error("标记损坏需至少一张损坏照片")

    # record_id 已知：先移动新文件（os.replace），再提交；失败删新文件
    new_damage_rels: list[str] = []
    new_damage_thumbs: list[str] = []
    try:
        if tag_temp is not None:
            new_tag_rel, _ = storage_service.finalize_tag_photo(
                tag_temp, tag_image, batch.batch_date, record.room_id,
                record.record_id, uuid.uuid4().hex,
            )
        if target_damaged == 1 and damage_temp_paths:
            new_damage_rels, new_damage_thumbs = storage_service.finalize_damage_files(
                damage_temp_paths, batch.batch_date, record.room_id,
                record.record_id, uuid.uuid4().hex,
            )
            moved_damage_photos = new_damage_rels
    except OSError:
        if new_tag_rel:
            storage_service.delete_files([new_tag_rel])
        storage_service.cleanup_temp(tag_temp)
        storage_service.cleanup_temp_many(damage_temp_paths)
        raise BusinessError(5000, "照片保存失败，请重试")

    # 回填字段
    old_tag = record.tag_photo_path or None
    if new_tag_rel is not None:
        record.tag_photo_path = new_tag_rel
        record.tag_thumb_path = new_tag_rel.replace(".jpg", "_thumb.jpg")
    if target_damaged == 0:
        record.is_damaged = 0
        record.damage_desc = None
        record.damage_photo_paths = None
        record.damage_thumb_paths = None
    else:
        record.is_damaged = 1
        record.damage_desc = final_desc
        record.damage_photo_paths = [p[0] for p in kept_pairs] + new_damage_rels
        record.damage_thumb_paths = [p[1] for p in kept_pairs] + new_damage_thumbs

    try:
        db.commit()
    except Exception:
        storage_service.delete_files([new_tag_rel] if new_tag_rel else [])
        storage_service.delete_files(moved_damage_photos)
        raise
    db.refresh(record)

    # 提交成功后删除旧文件（标签更换、损坏移除/取消），失败仅留垃圾不影响数据
    if new_tag_rel is not None and old_tag:
        storage_service.delete_files([old_tag])
    if removed_photos:
        storage_service.delete_files(removed_photos)

    return {
        "record": record_to_dict(record, _room_name(db, record)),
        "duplicate": duplicate,
        "cross_batch_warning": cross_warning,
    }


# ---------------- 18.3 重复编码处理（F-23，closed 允许） ----------------
def dup_handle(db: Session, record_id: int, payload: dict) -> dict:
    record = _get_admin_record(db, record_id)  # 软删/不存在 → 4040
    if record.status != "duplicate_code":
        raise status_not_allowed("该记录不是重复编码记录，无需处理")  # 4094

    operator = (payload.get("operator_name") or "").strip()
    if not operator:
        raise param_error("operator_name 不能为空")
    new_status = payload.get("dup_handle_status")
    if new_status not in ("pending", "relabeled", "resolved"):
        raise param_error("dup_handle_status 只能为 pending/relabeled/resolved")

    remark = payload.get("dup_handle_remark")
    if remark is not None:
        remark = remark.strip() or None
    if remark and len(remark) > 255:
        raise param_error("dup_handle_remark 长度不能超过 255")

    at = datetime.now()
    if new_status == "pending":
        # 回置：清空 by/at，保留原备注
        record_repo.apply_dup_handle(
            db, record, "pending", record.dup_handle_remark, operator, at
        )
    else:
        record_repo.apply_dup_handle(db, record, new_status, remark, operator, at)
    db.commit()
    db.refresh(record)
    return record_to_dict(record, _room_name(db, record))
