# -*- coding: utf-8 -*-
"""房间业务（api-contract 5.1~5.7）。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.response import (
    BusinessError,
    not_found,
    param_error,
    room_has_records,
    room_name_duplicate,
)
from app.db.models.room import Room
from app.repositories import batch_repo, claim_repo, host_photo_repo, record_repo, room_repo
from app.services import batch_service, serializers, storage_service


# 固定口令管理员操作人（与 admin_batches.py 一致；不引入登录体系）
ADMIN_OPERATOR = "系统管理员"


# ---------------- H5 启用列表（5.1 两个视图） ----------------
def enabled_tech_view(db: Session, batch_id: int) -> dict:
    """技术勾选页：enabled=1 房间 + 该批次 active 认领状态。"""
    batch = batch_service.require_batch(db, batch_id)
    batch_service.require_open(batch)
    rooms = room_repo.list_enabled(db)
    claim_map = claim_repo.get_active_map(db, batch_id, [r.room_id for r in rooms])
    items = []
    for room in rooms:
        claim = claim_map.get(room.room_id)
        items.append({
            "room_id": room.room_id,
            "room_name": room.room_name,
            "room_no": room.room_no,
            "room_type": room.room_type,
            "floor": room.floor,
            "claimed_by_name": claim.claimer_name if claim else None,
            "claimed_by_me": False,  # 技术视图无当前身份，由前端按姓名自行比对
            "owner_is_me": False,
        })
    return {"items": items}


def enabled_manager_view(db: Session, owner_name: str) -> dict:
    """店长选房页：enabled=1 房间，owner_is_me 标记长期负责房间。"""
    rooms = room_repo.list_enabled(db)
    items = []
    for room in rooms:
        items.append({
            "room_id": room.room_id,
            "room_name": room.room_name,
            "room_no": room.room_no,
            "room_type": room.room_type,
            "floor": room.floor,
            "claimed_by_name": None,
            "claimed_by_me": False,
            "owner_is_me": room.owner_store_manager == owner_name,
        })
    return {"items": items}


# ---------------- 后台列表/详情/CRUD ----------------
def admin_list(
    db: Session,
    room_type: Optional[str],
    floor: Optional[int],
    enabled: Optional[int],
    keyword: Optional[str],
    page: int,
    page_size: int,
) -> dict:
    rows, total = room_repo.admin_list(
        db, room_type, floor, enabled, keyword,
        (page - 1) * page_size, page_size,
    )
    usage = room_repo.rooms_with_usage(db, [r.room_id for r in rows])
    items = []
    for room in rows:
        u = usage.get(room.room_id, {"has_records": False})
        d = serializers.room_to_dict(room)
        d["has_records"] = bool(u.get("has_records") or u.get("has_claims"))
        items.append(d)
    return {"page": page, "page_size": page_size, "total": total, "items": items}


def admin_detail(db: Session, room_id: int) -> dict:
    room = room_repo.get_by_id(db, room_id)
    if room is None:
        raise not_found("房间不存在")
    return serializers.room_to_dict(room)


def _create_room_obj(data: dict) -> Room:
    return Room(
        room_name=data["room_name"].strip(),
        room_no=(data.get("room_no") or None),
        room_type=data["room_type"],
        floor=data.get("floor"),
        owner_store_manager=data.get("owner_store_manager") or None,
        remark=data.get("remark") or None,
    )


def create_room(db: Session, body) -> dict:
    data = body.model_dump()
    if room_repo.get_by_name(db, data["room_name"].strip()):
        raise room_name_duplicate()
    room = _create_room_obj(data)
    room_repo.add(db, room)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise room_name_duplicate()
    db.refresh(room)
    return serializers.room_to_dict(room)


def update_room(db: Session, room_id: int, body) -> dict:
    room = room_repo.get_by_id(db, room_id)
    if room is None:
        raise not_found("房间不存在")
    data = body.model_dump()
    name = data["room_name"].strip()
    existing = room_repo.get_by_name(db, name)
    if existing and existing.room_id != room_id:
        raise room_name_duplicate()
    room.room_name = name
    room.room_no = data.get("room_no") or None
    room.room_type = data["room_type"]
    room.floor = data.get("floor")
    room.owner_store_manager = data.get("owner_store_manager") or None
    room.remark = data.get("remark") or None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise room_name_duplicate()
    db.refresh(room)
    return serializers.room_to_dict(room)


def set_enabled(db: Session, room_id: int, enabled: int) -> dict:
    room = room_repo.get_by_id(db, room_id)
    if room is None:
        raise not_found("房间不存在")
    room.enabled = enabled
    db.commit()
    db.refresh(room)
    return serializers.room_to_dict(room)


def batch_disable(db: Session, room_ids: list[int]) -> dict:
    rooms = room_repo.get_by_ids(db, room_ids)
    found = {r.room_id for r in rooms}
    missing = [rid for rid in room_ids if rid not in found]
    if missing:
        raise not_found(f"房间不存在：{','.join(str(i) for i in missing)}")
    for room in rooms:
        room.enabled = 0
    db.commit()
    return {"room_ids": [r.room_id for r in rooms], "disabled_count": len(rooms)}


def delete_room(
    db: Session,
    room_id: int,
    force: int = 0,
    scope: Optional[str] = None,
    batch_id: Optional[int] = None,
) -> dict:
    """5.7 删除房间（v0.3.1 强制级联软删）。

    - 空房间（无任何记录/认领行，沿用 room_repo.has_usage 历史硬删判定）：
      与 force 无关，直接物理删除，mode=hard；
    - 非空且 force≠1：抛 4093，data 含 record_count/claim_count/batch_count/current_batch；
    - 非空且 force=1：
      * scope 非法/缺失 → 4000；scope=current_batch 缺 batch_id → 4000；
      * 批次不存在/软删 → 4040；
      * current_batch：单事务仅软删该批次记录 + 释放该批次 active 认领，房间保持 enabled；
        若该批次本就无有效记录/认领 → mode=noop（计数 0，不报错）；
      * all_history：单事务软删全部记录 + 释放全部认领 + 房间 is_deleted=1。
      任一子步失败整体回滚。
    """
    room = room_repo.get_by_id(db, room_id)
    if room is None:
        raise not_found("房间不存在或已删除")

    used = room_repo.has_usage(db, room_id)

    # 空房间：物理硬删（与 force 无关）
    if not used:
        room_repo.delete(db, room)
        db.commit()
        return {"mode": "hard", "room_id": room_id, "deleted": True}

    # 非空且未强删 → 4093（带影响面计数）
    if force != 1:
        usage = room_repo.usage_counts(db, room_id)
        today_batch = batch_service.get_current(db, "full_zone")
        current_batch = None
        if today_batch is not None:
            cb = room_repo.usage_counts(db, room_id, batch_id=today_batch.batch_id)
            current_batch = {
                "batch_id": today_batch.batch_id,
                "batch_name": today_batch.batch_name,
                "record_count": cb["record_count"],
                "claim_count": cb["claim_count"],
                "host_photo_count": cb["host_photo_count"],
            }
        raise room_has_records(
            message="该房间已有清点记录或认领，无法直接删除",
            data={
                "room_id": room.room_id,
                "room_name": room.room_name,
                "record_count": usage["record_count"],
                "claim_count": usage["claim_count"],
                "host_photo_count": usage["host_photo_count"],
                "batch_count": usage["batch_count"],
                "current_batch": current_batch,
            },
        )

    # force=1：校验 scope / batch_id / 批次存在性
    if scope not in ("current_batch", "all_history"):
        raise param_error("force=1 删除房间时必须指定 scope=current_batch 或 all_history")

    now = datetime.now()
    try:
        if scope == "current_batch":
            if batch_id is None:
                raise param_error("scope=current_batch 必须带 batch_id")
            batch = batch_repo.get_by_id(db, batch_id)  # 仅有效批次（软删批次 → None）
            if batch is None:
                raise not_found("批次不存在或已删除")
            rec_count = record_repo.soft_delete_effective_by_room_batch(
                db, room_id, batch_id, ADMIN_OPERATOR, now
            )
            claim_count = claim_repo.release_active_by_room_batch(db, room_id, batch_id)
            host_count = host_photo_repo.count_for_room(db, room_id, batch_id)
            host_paths = host_photo_repo.delete_by_room(db, room_id, batch_id)
            db.commit()
            storage_service.delete_files(host_paths)
            mode = "noop" if (rec_count == 0 and claim_count == 0 and host_count == 0) else "current_batch"
            return {
                "mode": mode,
                "room_id": room_id,
                "batch_id": batch_id,
                "deleted_record_count": rec_count,
                "released_claim_count": claim_count,
                "deleted_host_photo_count": host_count,
            }

        # all_history：软删全部记录 + 释放全部认领 + 房间软删
        rec_count = record_repo.soft_delete_effective_by_room(db, room_id, ADMIN_OPERATOR, now)
        claim_count = claim_repo.release_active_by_room(db, room_id)
        host_count = host_photo_repo.count_for_room(db, room_id)
        host_paths = host_photo_repo.delete_by_room(db, room_id)
        room_repo.mark_deleted(db, room, now)
        db.commit()
        storage_service.delete_files(host_paths)
        return {
            "mode": "all_history",
            "room_id": room_id,
            "deleted_record_count": rec_count,
            "released_claim_count": claim_count,
            "deleted_host_photo_count": host_count,
            "room_deleted": True,
        }
    except BusinessError:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
