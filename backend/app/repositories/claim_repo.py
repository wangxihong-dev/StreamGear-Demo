# -*- coding: utf-8 -*-
"""房间认领数据访问。"""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.models.room_claim import RoomClaim


def get_active(db: Session, batch_id: int, room_id: int) -> Optional[RoomClaim]:
    """某批次某房间当前 active 认领。"""
    return db.execute(
        select(RoomClaim).where(
            RoomClaim.batch_id == batch_id,
            RoomClaim.room_id == room_id,
            RoomClaim.status == "active",
        )
    ).scalar_one_or_none()


def get_active_map(db: Session, batch_id: int, room_ids: List[int]) -> dict[int, RoomClaim]:
    """批量取一批房间的 active 认领。"""
    if not room_ids:
        return {}
    rows = db.execute(
        select(RoomClaim).where(
            RoomClaim.batch_id == batch_id,
            RoomClaim.room_id.in_(room_ids),
            RoomClaim.status == "active",
        )
    ).scalars().all()
    return {c.room_id: c for c in rows}


def list_active_by_claimer(
    db: Session, batch_id: int, claimer_name: str
) -> List[RoomClaim]:
    """我的房间（active）。"""
    return list(
        db.execute(
            select(RoomClaim)
            .where(
                RoomClaim.batch_id == batch_id,
                RoomClaim.claimer_name == claimer_name,
                RoomClaim.status == "active",
            )
            .order_by(RoomClaim.claim_id.asc())
        ).scalars().all()
    )


def list_all_active(db: Session, batch_id: int) -> List[RoomClaim]:
    """看板用：某批次全部 active 认领。"""
    return list(
        db.execute(
            select(RoomClaim).where(
                RoomClaim.batch_id == batch_id,
                RoomClaim.status == "active",
            )
        ).scalars().all()
    )


def add(db: Session, claim: RoomClaim) -> RoomClaim:
    db.add(claim)
    db.flush()
    return claim


def count_active_by_batch(db: Session, batch_id: int) -> int:
    """某批次 active 认领数（删除判空口径）。"""
    return int(
        db.execute(
            select(func.count(RoomClaim.claim_id)).where(
                RoomClaim.batch_id == batch_id,
                RoomClaim.status == "active",
            )
        ).scalar_one()
        or 0
    )


def release_active_by_batch(db: Session, batch_id: int) -> int:
    """非空批次级联软删：把该批次全部 active 认领置为 released（architecture 13.3）。

    保留历史改派链（reassigned_*），仅把 active 行释放；返回受影响行数。
    """
    result = db.execute(
        update(RoomClaim)
        .where(
            RoomClaim.batch_id == batch_id,
            RoomClaim.status == "active",
        )
        .values(status="released")
    )
    db.flush()
    return result.rowcount or 0


def release_active_by_room(db: Session, room_id: int) -> int:
    """all_history：把该房间跨批次全部 active 认领置为 released。

    与 release_active_by_batch 同构，仅过滤条件由批次换成房间；保留历史改派链。
    返回受影响行数。
    """
    result = db.execute(
        update(RoomClaim)
        .where(
            RoomClaim.room_id == room_id,
            RoomClaim.status == "active",
        )
        .values(status="released")
    )
    db.flush()
    return result.rowcount or 0


def release_active_by_room_batch(db: Session, room_id: int, batch_id: int) -> int:
    """current_batch：仅释放该房间在指定批次内的 active 认领，其他批次认领不动。
    返回受影响行数。
    """
    result = db.execute(
        update(RoomClaim)
        .where(
            RoomClaim.room_id == room_id,
            RoomClaim.batch_id == batch_id,
            RoomClaim.status == "active",
        )
        .values(status="released")
    )
    db.flush()
    return result.rowcount or 0


def hard_delete_all_by_batch(db: Session, batch_id: int) -> int:
    """空批次物理删除：物理删除该批次全部认领行（仅用于空批次硬删，满足 FK）。

    空判定下已无 active 认领，此处清理的是 released/reassigned 历史行。
    """
    rows = db.execute(
        select(RoomClaim).where(RoomClaim.batch_id == batch_id)
    ).scalars().all()
    for c in rows:
        db.delete(c)
    db.flush()
    return len(rows)
