# -*- coding: utf-8 -*-
"""批次数据访问（is_deleted 收口、有效唯一查询、删除计数）。

- 所有"批次查询"统一只返回有效批次（is_deleted=0），覆盖 4.1/4.2/4.3/4.4/4.10/
  看板/H5/导出；软删批次需显式 include_deleted（删除事务用）；
- 有效批次"同日期同类型唯一"靠 uk_stocktake_date_type(batch_date,batch_type,active_key)
  保证（active_key 为 STORED 生成列：有效=1，软删=NULL）；
- 计数口径（architecture 13.3）：device_count=有效设备记录数，claim_count=active 认领数。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, List, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.db.models.device_record import DeviceRecord
from app.db.models.host_photo import HostPhoto
from app.db.models.room_claim import RoomClaim
from app.db.models.stocktake import Stocktake

# 有效批次条件（统一收口，禁止散落各处）
EFFECTIVE = Stocktake.is_deleted == 0


def get_by_id(
    db: Session, batch_id: int, include_deleted: bool = False
) -> Optional[Stocktake]:
    """按主键取批次；默认只取有效批次（软删返回 None，接口层表现为 4040）。"""
    stmt = select(Stocktake).where(Stocktake.batch_id == batch_id)
    if not include_deleted:
        stmt = stmt.where(EFFECTIVE)
    return db.execute(stmt).scalar_one_or_none()


def get_for_update(
    db: Session, batch_id: int, include_deleted: bool = True
) -> Optional[Stocktake]:
    """删除事务：SELECT ... FOR UPDATE 行锁读批次（architecture 13.3）。"""
    stmt = select(Stocktake).where(Stocktake.batch_id == batch_id)
    if not include_deleted:
        stmt = stmt.where(EFFECTIVE)
    stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def get_active_by_date_type(
    db: Session, day: date, batch_type: str
) -> Optional[Stocktake]:
    """有效批次唯一查询：同日期同类型的有效批次（无/已软删均返回 None）。"""
    return db.execute(
        select(Stocktake).where(
            Stocktake.batch_date == day,
            Stocktake.batch_type == batch_type,
            EFFECTIVE,
        )
    ).scalar_one_or_none()


def get_today(db: Session, batch_type: str, today: date) -> Optional[Stocktake]:
    """当天指定类型【有效】批次；不存在返回 None（daily 懒创建、full_zone 引导创建）。"""
    return get_active_by_date_type(db, today, batch_type)


def count_any_effective(db: Session) -> int:
    """系统中有效批次总数（18.1 AT-106：一个批次都没有时引导先建批次）。"""
    return int(
        db.execute(
            select(func.count(Stocktake.batch_id)).where(EFFECTIVE)
        ).scalar_one()
        or 0
    )


def add(db: Session, batch: Stocktake) -> Stocktake:
    db.add(batch)
    db.flush()
    return batch


def list_paginated(
    db: Session,
    batch_type: Optional[str],
    offset: int,
    limit: int,
) -> Tuple[List[Stocktake], int]:
    """历史批次列表（按 batch_date 倒序，仅返回有效批次）。"""
    conds = [EFFECTIVE]
    if batch_type:
        conds.append(Stocktake.batch_type == batch_type)
    stmt = select(Stocktake)
    count_stmt = select(Stocktake.batch_id)
    for c in conds:
        stmt = stmt.where(c)
        count_stmt = count_stmt.where(c)
    total = len(db.execute(count_stmt).all())
    rows = db.execute(
        stmt.order_by(desc(Stocktake.batch_date), desc(Stocktake.batch_id))
        .offset(offset)
        .limit(limit)
    ).scalars().all()
    return list(rows), total


# ---------------- 删除计数（architecture 13.3 count_effective） ----------------
def count_effective(db: Session, batch_id: int) -> dict:
    """返回 {device_count, claim_count}：只统计有效记录与 active 认领。"""
    device_count = db.execute(
        select(func.count(DeviceRecord.record_id)).where(
            DeviceRecord.batch_id == batch_id,
            DeviceRecord.is_deleted == 0,
        )
    ).scalar_one()
    claim_count = db.execute(
        select(func.count(RoomClaim.claim_id)).where(
            RoomClaim.batch_id == batch_id,
            RoomClaim.status == "active",
        )
    ).scalar_one()
    host_photo_count = db.execute(
        select(func.count(HostPhoto.host_photo_id)).where(HostPhoto.batch_id == batch_id)
    ).scalar_one()
    return {
        "device_count": int(device_count or 0),
        "claim_count": int(claim_count or 0),
        "host_photo_count": int(host_photo_count or 0),
    }


# ---------------- 软删 / 硬删 ----------------
def mark_deleted(db: Session, batch: Stocktake, deleted_at: datetime) -> None:
    """非空批次级联删除：标记批次软删（is_deleted=1、deleted_at）。"""
    batch.is_deleted = 1
    batch.deleted_at = deleted_at
    db.flush()


def hard_delete(db: Session, batch: Stocktake) -> None:
    """空批次物理删除。调用方须保证子表已无任何行（FK ON DELETE RESTRICT）。"""
    db.delete(batch)
    db.flush()
