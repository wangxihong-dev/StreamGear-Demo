# -*- coding: utf-8 -*-
"""host_photo 数据访问与删除级联辅助。"""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.host_photo import HostPhoto
from app.db.models.stocktake import Stocktake


def add(db: Session, photo: HostPhoto) -> HostPhoto:
    db.add(photo)
    db.flush()
    return photo


def get_by_id(db: Session, host_photo_id: int, *, lock: bool = False) -> Optional[HostPhoto]:
    stmt = (
        select(HostPhoto)
        .join(Stocktake, Stocktake.batch_id == HostPhoto.batch_id)
        .where(HostPhoto.host_photo_id == host_photo_id, Stocktake.is_deleted == 0)
    )
    if lock:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def list_for_export(
    db: Session,
    batch_id: int,
    room_ids: Optional[List[int]] = None,
    room_type: Optional[str] = None,
    floor: Optional[int] = None,
) -> List[HostPhoto]:
    from app.db.models.room import Room

    stmt = (
        select(HostPhoto)
        .join(Stocktake, Stocktake.batch_id == HostPhoto.batch_id)
        .join(Room, Room.room_id == HostPhoto.room_id)
        .where(HostPhoto.batch_id == batch_id, Stocktake.is_deleted == 0)
    )
    if room_ids:
        stmt = stmt.where(HostPhoto.room_id.in_(room_ids))
    if room_type:
        stmt = stmt.where(Room.room_type == room_type)
    if floor is not None:
        stmt = stmt.where(Room.floor == floor)
    stmt = stmt.order_by(HostPhoto.room_id.asc(), HostPhoto.shot_at.asc(), HostPhoto.host_photo_id.asc())
    return list(db.execute(stmt).scalars().all())


def count_for_batch(db: Session, batch_id: int) -> int:
    return int(db.execute(
        select(func.count(HostPhoto.host_photo_id)).where(HostPhoto.batch_id == batch_id)
    ).scalar_one() or 0)


def count_for_room(db: Session, room_id: int, batch_id: Optional[int] = None) -> int:
    conds = [HostPhoto.room_id == room_id]
    if batch_id is not None:
        conds.append(HostPhoto.batch_id == batch_id)
    return int(db.execute(
        select(func.count(HostPhoto.host_photo_id)).where(*conds)
    ).scalar_one() or 0)


def _delete_rows(db: Session, rows: List[HostPhoto]) -> List[str]:
    paths = [path for row in rows for path in (row.photo_path, row.thumb_path) if path]
    for row in rows:
        db.delete(row)
    db.flush()
    return paths


def delete_by_batch(db: Session, batch_id: int) -> List[str]:
    rows = list(db.execute(select(HostPhoto).where(HostPhoto.batch_id == batch_id)).scalars().all())
    return _delete_rows(db, rows)


def delete_by_room(db: Session, room_id: int, batch_id: Optional[int] = None) -> List[str]:
    conds = [HostPhoto.room_id == room_id]
    if batch_id is not None:
        conds.append(HostPhoto.batch_id == batch_id)
    rows = list(db.execute(select(HostPhoto).where(*conds)).scalars().all())
    return _delete_rows(db, rows)
