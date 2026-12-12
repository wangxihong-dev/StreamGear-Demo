# -*- coding: utf-8 -*-
"""
DTO 序列化（api-contract 第 3 节冻结字段）。

数据库存相对路径（如 ``20261018/88/102456_abc.jpg``），DTO 统一给
``/uploads/...`` 内部 URL；时间统一 ``YYYY-MM-DD HH:mm:ss``。
"""
from __future__ import annotations

from typing import Optional

from app.core.response import fmt_date, fmt_datetime
from app.db.models.device_record import DeviceRecord
from app.db.models.room import Room
from app.db.models.room_claim import RoomClaim
from app.db.models.stocktake import Stocktake

URL_PREFIX = "/uploads"


def photo_url(rel_path: Optional[str]) -> Optional[str]:
    """相对路径 → /uploads 内部 URL；空值原样返回。"""
    if not rel_path:
        return None
    if rel_path.startswith("http"):
        return rel_path
    return f"{URL_PREFIX}/{rel_path.lstrip('/')}"


def photo_urls(rel_paths: Optional[list]) -> list:
    """路径数组 → URL 数组（None 安全，JSON 列可能为 None）。"""
    if not rel_paths:
        return []
    return [photo_url(p) for p in rel_paths if p]


def rel_from_photo_url(url: Optional[str]) -> Optional[str]:
    """photo_url 的逆：/uploads/... URL → 相对路径（18.2 keep_damage_urls 反查用）。"""
    if not url:
        return None
    if url.startswith("http"):
        return url
    if url.startswith(URL_PREFIX + "/"):
        return url[len(URL_PREFIX) + 1:].lstrip("/")
    return url.lstrip("/")


def batch_to_dict(batch: Stocktake) -> dict:
    """批次对象。"""
    return {
        "batch_id": batch.batch_id,
        "batch_type": batch.batch_type,
        "batch_name": batch.batch_name,
        "batch_date": fmt_date(batch.batch_date),
        "status": batch.status,
        "created_by_name": batch.created_by_name,
        "closed_by_name": batch.closed_by_name,
        "created_at": fmt_datetime(batch.created_at),
        "closed_at": fmt_datetime(batch.closed_at),
        "is_deleted": int(batch.is_deleted or 0),
    }


def room_to_dict(room: Room) -> dict:
    """Room DTO（api-contract 3.1）。"""
    return {
        "room_id": room.room_id,
        "room_name": room.room_name,
        "room_no": room.room_no,
        "room_type": room.room_type,
        "floor": room.floor,
        "owner_store_manager": room.owner_store_manager,
        "enabled": room.enabled,
        "remark": room.remark,
        "is_deleted": int(room.is_deleted or 0),
        "created_at": fmt_datetime(room.created_at),
        "updated_at": fmt_datetime(room.updated_at),
    }


def claim_to_dict(claim: RoomClaim) -> dict:
    """Claim DTO（api-contract 3.2）。"""
    return {
        "claim_id": claim.claim_id,
        "batch_id": claim.batch_id,
        "room_id": claim.room_id,
        "claim_type": claim.claim_type,
        "claimer_name": claim.claimer_name,
        "status": claim.status,
        "claimed_at": fmt_datetime(claim.claimed_at),
        "reassigned_to_name": claim.reassigned_to_name,
        "reassigned_by_name": claim.reassigned_by_name,
        "reassigned_at": fmt_datetime(claim.reassigned_at),
    }


def record_to_dict(record: DeviceRecord, current_room_name: Optional[str] = None) -> dict:
    """DeviceRecord DTO（api-contract 3.3）。

    ``room_name`` 为当前房间名（未提交记录实时显示）；已提交记录用快照。
    """
    room_name = (
        record.room_name_snapshot
        if record.room_name_snapshot
        else current_room_name
    )
    return {
        "record_id": record.record_id,
        "batch_id": record.batch_id,
        "batch_type": record.batch_type,
        "room_id": record.room_id,
        "room_name": room_name,
        "room_name_snapshot": record.room_name_snapshot,
        "room_no": record.room_no,
        "room_type": record.room_type,
        "floor": record.floor,
        "claim_type": record.claim_type,
        "photographer_role": record.photographer_role,
        "photographer_name": record.photographer_name,
        "asset_no": record.asset_no,
        "asset_type": record.asset_type,
        "asset_name": record.asset_name,
        "brand": record.brand,
        "sku": record.sku,
        "code_type": record.code_type,
        "confidence": record.confidence,
        "status": record.status,
        "is_damaged": record.is_damaged,
        "need_recheck": record.need_recheck,
        "tag_photo_url": photo_url(record.tag_photo_path),
        "tag_thumb_url": photo_url(record.tag_thumb_path),
        "damage_photo_urls": photo_urls(record.damage_photo_paths),
        "damage_thumb_urls": photo_urls(record.damage_thumb_paths),
        "damage_desc": record.damage_desc,
        "duplicate_ref_room": record.duplicate_ref_room,
        "duplicate_ref_record_id": record.duplicate_ref_record_id,
        "dup_handle_status": record.dup_handle_status,
        "dup_handle_remark": record.dup_handle_remark,
        "dup_handle_by_name": record.dup_handle_by_name,
        "dup_handle_at": fmt_datetime(record.dup_handle_at),
        "ocr_raw_text": record.ocr_raw_text,
        "retry_count": record.retry_count,
        "is_deleted": record.is_deleted,
        "shot_at": fmt_datetime(record.shot_at),
        "submitted_at": fmt_datetime(record.submitted_at),
        "created_at": fmt_datetime(record.created_at),
        "updated_at": fmt_datetime(record.updated_at),
    }
