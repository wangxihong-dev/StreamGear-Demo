# -*- coding: utf-8 -*-
"""房间数据访问。"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.device_record import DeviceRecord
from app.db.models.host_photo import HostPhoto
from app.db.models.room import Room
from app.db.models.room_claim import RoomClaim

# 有效房间条件（软删房间默认不出现在任何列表/详情/看板/H5/查重）
EFFECTIVE = Room.is_deleted == 0


def get_by_id(db: Session, room_id: int) -> Optional[Room]:
    """按 id 取有效房间；软删房间返回 None（接口层表现为 4040）。"""
    return db.execute(
        select(Room).where(Room.room_id == room_id, EFFECTIVE)
    ).scalar_one_or_none()


def get_by_ids(db: Session, room_ids: List[int], include_deleted: bool = False) -> List[Room]:
    """按 id 批量取房间。默认只返回有效房间（is_deleted=0）；
    include_deleted=True 才含软删房间（仅供历史数据回显，调用方需自行确认口径）。
    """
    if not room_ids:
        return []
    stmt = select(Room).where(Room.room_id.in_(room_ids))
    if not include_deleted:
        stmt = stmt.where(EFFECTIVE)
    return list(db.execute(stmt).scalars().all())


def get_by_name(db: Session, room_name: str) -> Optional[Room]:
    """按名查重（4092）：只看有效房间；软删同名房间不占用 room_name（active_key=NULL）。"""
    return db.execute(
        select(Room).where(Room.room_name == room_name, EFFECTIVE)
    ).scalar_one_or_none()


def list_enabled(db: Session) -> List[Room]:
    """H5 启用房间列表（按楼层、房号排序；不含软删房间）。"""
    return list(
        db.execute(
            select(Room).where(Room.enabled == 1, EFFECTIVE).order_by(
                Room.floor.asc(), Room.room_no.asc(), Room.room_id.asc()
            )
        ).scalars().all()
    )


def list_for_owner(db: Session, owner_name: str) -> List[Room]:
    """店长长期负责房间（enabled=1、未软删，按姓名精确匹配）。"""
    return list(
        db.execute(
            select(Room).where(
                Room.enabled == 1, Room.owner_store_manager == owner_name, EFFECTIVE
            ).order_by(Room.floor.asc(), Room.room_no.asc(), Room.room_id.asc())
        ).scalars().all()
    )


def admin_list(
    db: Session,
    room_type: Optional[str],
    floor: Optional[int],
    enabled: Optional[int],
    keyword: Optional[str],
    offset: int,
    limit: int,
) -> Tuple[List[Room], int]:
    """后台房间列表（筛选+搜索，分页；不含软删房间）。"""
    conds = [EFFECTIVE]
    if room_type:
        conds.append(Room.room_type == room_type)
    if floor is not None:
        conds.append(Room.floor == floor)
    if enabled is not None:
        conds.append(Room.enabled == enabled)
    if keyword:
        conds.append(Room.room_name.like(f"%{keyword}%"))
    stmt = select(Room)
    count_stmt = select(func.count(Room.room_id))
    for c in conds:
        stmt = stmt.where(c)
        count_stmt = count_stmt.where(c)
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        stmt.order_by(Room.floor.asc(), Room.room_no.asc(), Room.room_id.asc())
        .offset(offset)
        .limit(limit)
    ).scalars().all()
    return list(rows), total


def rooms_with_usage(db: Session, room_ids: List[int]) -> dict[int, dict]:
    """批量查每个房间是否有记录（含软删除）/认领历史。"""
    result = {rid: {"has_records": False, "has_claims": False} for rid in room_ids}
    if not room_ids:
        return result
    rec_rows = db.execute(
        select(DeviceRecord.room_id, func.count(DeviceRecord.record_id))
        .where(DeviceRecord.room_id.in_(room_ids))
        .group_by(DeviceRecord.room_id)
    ).all()
    for rid, cnt in rec_rows:
        result.setdefault(rid, {"has_records": False, "has_claims": False})
        result[rid]["has_records"] = cnt > 0
    claim_rows = db.execute(
        select(RoomClaim.room_id, func.count(RoomClaim.claim_id))
        .where(RoomClaim.room_id.in_(room_ids))
        .group_by(RoomClaim.room_id)
    ).all()
    for rid, cnt in claim_rows:
        result.setdefault(rid, {"has_records": False, "has_claims": False})
        result[rid]["has_claims"] = cnt > 0
    host_rows = db.execute(
        select(HostPhoto.room_id, func.count(HostPhoto.host_photo_id))
        .where(HostPhoto.room_id.in_(room_ids))
        .group_by(HostPhoto.room_id)
    ).all()
    for rid, cnt in host_rows:
        result.setdefault(rid, {"has_records": False, "has_claims": False})
        result[rid]["has_records"] = bool(result[rid]["has_records"] or cnt > 0)
    return result


def has_usage(db: Session, room_id: int) -> bool:
    """单个房间是否有记录（含软删除）或认领历史（5.7 物理删除前置校验）。"""
    usage = rooms_with_usage(db, [room_id]).get(room_id)
    return bool(usage and (usage["has_records"] or usage["has_claims"]))


def add(db: Session, room: Room) -> Room:
    db.add(room)
    db.flush()
    return room


def delete(db: Session, room: Room) -> None:
    db.delete(room)
    db.flush()


def mark_deleted(db: Session, room: Room, now: datetime) -> None:
    """all_history 级联删除：房间置软删（is_deleted=1、deleted_at；active_key 自动置 NULL）。"""
    room.is_deleted = 1
    room.deleted_at = now
    db.flush()


def usage_counts(db: Session, room_id: int, batch_id: Optional[int] = None) -> dict:
    """5.7 删除影响面计数。

    不带 batch_id：返回跨批次有效记录数 record_count、active 认领数 claim_count、
    有效记录覆盖的批次数 batch_count。
    带 batch_id：仅返回该批次内有效记录数 record_count 与 active 认领数 claim_count
    （供 4093 的 current_batch 与 current_batch 范围删除前后核对）。
    """
    rec_conds = [DeviceRecord.room_id == room_id, DeviceRecord.is_deleted == 0]
    claim_conds = [RoomClaim.room_id == room_id, RoomClaim.status == "active"]
    if batch_id is not None:
        rec_conds.append(DeviceRecord.batch_id == batch_id)
        claim_conds.append(RoomClaim.batch_id == batch_id)
    record_count = db.execute(
        select(func.count(DeviceRecord.record_id)).where(*rec_conds)
    ).scalar_one()
    claim_count = db.execute(
        select(func.count(RoomClaim.claim_id)).where(*claim_conds)
    ).scalar_one()
    host_conds = [HostPhoto.room_id == room_id]
    if batch_id is not None:
        host_conds.append(HostPhoto.batch_id == batch_id)
    host_photo_count = db.execute(
        select(func.count(HostPhoto.host_photo_id)).where(*host_conds)
    ).scalar_one()
    result = {
        "record_count": int(record_count or 0),
        "claim_count": int(claim_count or 0),
        "host_photo_count": int(host_photo_count or 0),
    }
    if batch_id is None:
        batch_ids = set(db.execute(
            select(DeviceRecord.batch_id).where(
                DeviceRecord.room_id == room_id, DeviceRecord.is_deleted == 0,
            ).distinct()
        ).scalars().all())
        batch_ids.update(db.execute(
            select(HostPhoto.batch_id).where(HostPhoto.room_id == room_id).distinct()
        ).scalars().all())
        result["batch_count"] = len(batch_ids)
    return result


def rooms_with_any_usage_for_batch(
    db: Session, batch_id: int
) -> set[int]:
    """看板用：该批次有认领或记录的全部房间 id（停用房间也显示）。"""
    claim_ids = set(
        db.execute(
            select(RoomClaim.room_id).where(RoomClaim.batch_id == batch_id)
        ).scalars().all()
    )
    rec_ids = set(
        db.execute(
            select(DeviceRecord.room_id)
            .where(DeviceRecord.batch_id == batch_id)
            .distinct()
        ).scalars().all()
    )
    host_ids = set(
        db.execute(
            select(HostPhoto.room_id).where(HostPhoto.batch_id == batch_id).distinct()
        ).scalars().all()
    )
    return claim_ids | rec_ids | host_ids
