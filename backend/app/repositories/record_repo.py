# -*- coding: utf-8 -*-
"""设备记录数据访问（查重、清单、统计、导出筛选的统一入口）。"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.orm import Session

from app.db.models.device_record import DeviceRecord

# 有效记录条件（未软删除）
EFFECTIVE = DeviceRecord.is_deleted == 0


def get_by_id(db: Session, record_id: int) -> Optional[DeviceRecord]:
    return db.get(DeviceRecord, record_id)


def add(db: Session, record: DeviceRecord) -> DeviceRecord:
    db.add(record)
    db.flush()
    return record


# ---------------- 查重（architecture 6.2） ----------------
def find_same_room(
    db: Session, batch_id: int, room_id: int, asset_no: str
) -> Optional[DeviceRecord]:
    """同批次 + 同房间 + 同编号 + 有效记录（硬拦截，指向最早一条）。"""
    return db.execute(
        select(DeviceRecord)
        .where(
            DeviceRecord.batch_id == batch_id,
            DeviceRecord.room_id == room_id,
            DeviceRecord.asset_no == asset_no,
            EFFECTIVE,
        )
        .order_by(DeviceRecord.record_id.asc())
    ).scalars().first()


def find_cross_room(
    db: Session, batch_id: int, room_id: int, asset_no: str
) -> Optional[DeviceRecord]:
    """同批次 + 不同房间 + 同编号 + 有效记录（指向最早一条）。"""
    return db.execute(
        select(DeviceRecord)
        .where(
            DeviceRecord.batch_id == batch_id,
            DeviceRecord.room_id != room_id,
            DeviceRecord.asset_no == asset_no,
            EFFECTIVE,
        )
        .order_by(DeviceRecord.record_id.asc())
    ).scalars().first()


def find_cross_batch(
    db: Session, batch_id: int, asset_no: str
) -> Optional[DeviceRecord]:
    """跨批次 + 同编号 + 有效记录（弱提示，指向最早一条）。"""
    return db.execute(
        select(DeviceRecord)
        .where(
            DeviceRecord.batch_id != batch_id,
            DeviceRecord.asset_no == asset_no,
            EFFECTIVE,
        )
        .order_by(DeviceRecord.record_id.asc())
    ).scalars().first()


def find_earliest_pair(
    db: Session, batch_id: int, asset_no: str, room_id: int
) -> Optional[DeviceRecord]:
    """查重公共入口：同房间优先，其次跨房间，再跨批次；返回对方（最早）记录。"""
    same = find_same_room(db, batch_id, room_id, asset_no)
    if same:
        return same
    cross = find_cross_room(db, batch_id, room_id, asset_no)
    if cross:
        return cross
    return find_cross_batch(db, batch_id, asset_no)


# ---------------- 本房间清单与统计 ----------------
def list_room_records(
    db: Session, batch_id: int, room_id: int, include_deleted: bool = False
) -> List[DeviceRecord]:
    """本房间本批次记录（默认仅有效）。"""
    stmt = select(DeviceRecord).where(
        DeviceRecord.batch_id == batch_id,
        DeviceRecord.room_id == room_id,
    )
    if not include_deleted:
        stmt = stmt.where(EFFECTIVE)
    return list(db.execute(stmt).scalars().all())


# 置顶排序键：uncertain / no_code / is_damaged=1 在前
_TOP_ORDER = case(
    (DeviceRecord.status == "uncertain", 0),
    (DeviceRecord.status == "no_code", 1),
    (DeviceRecord.is_damaged == 1, 2),
    else_=3,
)


def list_room_records_sorted(
    db: Session, batch_id: int, room_id: int
) -> List[DeviceRecord]:
    """8.5 本房间清单：uncertain/no_code/损坏置顶，其余 shot_at 倒序。"""
    return list(
        db.execute(
            select(DeviceRecord)
            .where(
                DeviceRecord.batch_id == batch_id,
                DeviceRecord.room_id == room_id,
                EFFECTIVE,
            )
            .order_by(_TOP_ORDER.asc(), DeviceRecord.shot_at.desc())
        ).scalars().all()
    )


def list_room_records_paged(
    db: Session, batch_id: int, room_id: int, offset: int, limit: int
) -> tuple[List[DeviceRecord], int]:
    """17.1 房间详情：有效明细分页（异常置顶、shot_at 倒序，口径同 8.5）。"""
    where = (
        DeviceRecord.batch_id == batch_id,
        DeviceRecord.room_id == room_id,
        EFFECTIVE,
    )
    total = db.execute(
        select(func.count(DeviceRecord.record_id)).where(*where)
    ).scalar_one()
    rows = db.execute(
        select(DeviceRecord)
        .where(*where)
        .order_by(_TOP_ORDER.asc(), DeviceRecord.shot_at.desc())
        .offset(offset)
        .limit(limit)
    ).scalars().all()
    return list(rows), int(total or 0)


def count_room_stats(db: Session, batch_id: int, room_id: int) -> dict:
    """本房间计数（口径同看板，Q-30：含无码/损坏/重复码/待补录）。"""
    rows = list_room_records(db, batch_id, room_id)
    return _stats_from_records(rows)


def _stats_from_records(records: List[DeviceRecord]) -> dict:
    total = len(records)
    return {
        "total_count": total,
        "uncertain_count": sum(1 for r in records if r.status == "uncertain"),
        "no_code_count": sum(1 for r in records if r.status == "no_code"),
        "damaged_count": sum(1 for r in records if r.is_damaged == 1),
        "duplicate_count": sum(1 for r in records if r.status == "duplicate_code"),
        "recheck_count": sum(1 for r in records if r.need_recheck == 1),
    }


def latest_submitted_at(
    db: Session, batch_id: int, room_id: int
) -> Optional[datetime]:
    """本房间本批次有效记录的最大 submitted_at（未提交为 None）。"""
    return db.execute(
        select(func.max(DeviceRecord.submitted_at)).where(
            DeviceRecord.batch_id == batch_id,
            DeviceRecord.room_id == room_id,
            EFFECTIVE,
        )
    ).scalar_one_or_none()


def room_aggregates(db: Session, batch_id: int) -> dict[int, dict]:
    """看板/我的房间批量聚合：room_id -> 计数 + submitted_at。"""
    records = list(
        db.execute(
            select(DeviceRecord).where(
                DeviceRecord.batch_id == batch_id,
                EFFECTIVE,
            )
        ).scalars().all()
    )
    grouped: dict[int, List[DeviceRecord]] = {}
    for r in records:
        grouped.setdefault(r.room_id, []).append(r)
    result: dict[int, dict] = {}
    for rid, rows in grouped.items():
        stats = _stats_from_records(rows)
        sub_times = [r.submitted_at for r in rows if r.submitted_at is not None]
        stats["submitted_at"] = max(sub_times) if sub_times else None
        stats["device_count"] = len(rows)
        result[rid] = stats
    return result


# ---------------- 后台总览/待补录 ----------------
def admin_list(
    db: Session,
    batch_id: Optional[int],
    room_id: Optional[int],
    status: Optional[str],
    is_damaged: Optional[int],
    photographer_name: Optional[str],
    include_deleted: bool,
    offset: int,
    limit: int,
) -> tuple[List[DeviceRecord], int]:
    conds = []
    if batch_id is not None:
        conds.append(DeviceRecord.batch_id == batch_id)
    if room_id is not None:
        conds.append(DeviceRecord.room_id == room_id)
    if status:
        conds.append(DeviceRecord.status == status)
    if is_damaged is not None:
        conds.append(DeviceRecord.is_damaged == is_damaged)
    if photographer_name:
        conds.append(DeviceRecord.photographer_name == photographer_name)
    if not include_deleted:
        conds.append(EFFECTIVE)
    stmt = select(DeviceRecord)
    count_stmt = select(func.count(DeviceRecord.record_id))
    for c in conds:
        stmt = stmt.where(c)
        count_stmt = count_stmt.where(c)
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        stmt.order_by(DeviceRecord.record_id.desc()).offset(offset).limit(limit)
    ).scalars().all()
    return list(rows), total


def list_recheck(db: Session, batch_id: Optional[int], room_id: Optional[int],
                 offset: int, limit: int) -> tuple[List[DeviceRecord], int]:
    """10.2 待补录：need_recheck=1 或 status=uncertain（有效记录）。"""
    conds = [
        EFFECTIVE,
        (DeviceRecord.need_recheck == 1) | (DeviceRecord.status == "uncertain"),
    ]
    if batch_id is not None:
        conds.append(DeviceRecord.batch_id == batch_id)
    if room_id is not None:
        conds.append(DeviceRecord.room_id == room_id)
    stmt = select(DeviceRecord)
    count_stmt = select(func.count(DeviceRecord.record_id))
    for c in conds:
        stmt = stmt.where(c)
        count_stmt = count_stmt.where(c)
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        stmt.order_by(DeviceRecord.record_id.desc()).offset(offset).limit(limit)
    ).scalars().all()
    return list(rows), total


# ---------------- 导出查询 ----------------
def list_for_export(
    db: Session,
    batch_id: int,
    room_ids: Optional[List[int]] = None,
    room_type: Optional[str] = None,
    floor: Optional[int] = None,
) -> List[DeviceRecord]:
    """导出通用筛选：有效记录（软删除不导出），按房间/拍照时间排序。"""
    from app.db.models.room import Room

    stmt = (
        select(DeviceRecord)
        .join(Room, Room.room_id == DeviceRecord.room_id)
        .where(DeviceRecord.batch_id == batch_id, EFFECTIVE)
    )
    if room_ids:
        stmt = stmt.where(DeviceRecord.room_id.in_(room_ids))
    if room_type:
        stmt = stmt.where(Room.room_type == room_type)
    if floor is not None:
        stmt = stmt.where(Room.floor == floor)
    stmt = stmt.order_by(
        DeviceRecord.room_id.asc(), DeviceRecord.shot_at.asc(), DeviceRecord.record_id.asc()
    )
    return list(db.execute(stmt).scalars().all())


def duplicate_groups(db: Session, batch_id: int) -> dict[str, List[DeviceRecord]]:
    """12.3 重复编码：按 (batch_id, asset_no) 分组，涉及 ≥2 个不同 room_id 的组全收。"""
    rows = list(
        db.execute(
            select(DeviceRecord)
            .where(
                DeviceRecord.batch_id == batch_id,
                DeviceRecord.asset_no.isnot(None),
                EFFECTIVE,
            )
            .order_by(DeviceRecord.record_id.asc())
        ).scalars().all()
    )
    grouped: dict[str, List[DeviceRecord]] = {}
    for r in rows:
        grouped.setdefault(r.asset_no, []).append(r)
    return {
        no: recs
        for no, recs in grouped.items()
        if len({r.room_id for r in recs}) >= 2
    }


# ---------------- 资产名称自动补全 ----------------
def distinct_asset_names(
    db: Session, asset_type: Optional[str], keyword: Optional[str], limit: int
) -> List[str]:
    """11.5 历史 asset_name 去重（有效记录）。"""
    stmt = select(DeviceRecord.asset_name).distinct().where(EFFECTIVE)
    if asset_type:
        stmt = stmt.where(DeviceRecord.asset_type == asset_type)
    if keyword:
        stmt = stmt.where(DeviceRecord.asset_name.like(f"%{keyword}%"))
    rows = db.execute(
        stmt.order_by(DeviceRecord.asset_name.asc()).limit(limit)
    ).scalars().all()
    return [n for n in rows if n]


# ---------------- v0.3 批次级联删除（architecture 13.3） ----------------
def count_effective_by_batch(db: Session, batch_id: int) -> int:
    """某批次有效设备记录数（未软删除；删除判空口径）。"""
    return int(
        db.execute(
            select(func.count(DeviceRecord.record_id)).where(
                DeviceRecord.batch_id == batch_id,
                EFFECTIVE,
            )
        ).scalar_one()
        or 0
    )


def soft_delete_effective_by_batch(
    db: Session, batch_id: int, deleted_by_name: str, now: datetime
) -> int:
    """非空批次级联软删：把该批次全部有效记录置为 is_deleted=1，
    deleted_at 记微秒（DATETIME(6)，锚定去重唯一键）、deleted_by_name 记操作人。
    返回受影响行数。
    """
    result = db.execute(
        update(DeviceRecord)
        .where(DeviceRecord.batch_id == batch_id, EFFECTIVE)
        .values(
            is_deleted=1,
            deleted_by_name=deleted_by_name,
            deleted_at=now,
        )
    )
    db.flush()
    return result.rowcount or 0


def soft_delete_effective_by_room(
    db: Session, room_id: int, deleted_by_name: str, now: datetime
) -> int:
    """all_history：把该房间跨批次全部有效记录置为 is_deleted=1，
    deleted_at 记微秒（锚定去重唯一键）、deleted_by_name 记操作人。
    与 soft_delete_effective_by_batch 同构，仅过滤条件由批次换成房间。返回受影响行数。
    """
    result = db.execute(
        update(DeviceRecord)
        .where(DeviceRecord.room_id == room_id, EFFECTIVE)
        .values(
            is_deleted=1,
            deleted_by_name=deleted_by_name,
            deleted_at=now,
        )
    )
    db.flush()
    return result.rowcount or 0


def soft_delete_effective_by_room_batch(
    db: Session, room_id: int, batch_id: int, deleted_by_name: str, now: datetime
) -> int:
    """current_batch：仅把该房间在指定批次内的有效记录置为 is_deleted=1，
    其他批次的记录不动。返回受影响行数。
    """
    result = db.execute(
        update(DeviceRecord)
        .where(
            DeviceRecord.room_id == room_id,
            DeviceRecord.batch_id == batch_id,
            EFFECTIVE,
        )
        .values(
            is_deleted=1,
            deleted_by_name=deleted_by_name,
            deleted_at=now,
        )
    )
    db.flush()
    return result.rowcount or 0


def hard_delete_all_by_batch(db: Session, batch_id: int) -> int:
    """空批次物理删除：先解除自引用 FK 再物理删除该批次全部记录。

    仅用于空批次硬删（architecture 13.3）；空判定下已无有效记录，
    此处清理的是历史软删记录，满足 fk_record_batch / fk_record_dupref 的 RESTRICT。
    """
    # 先把批内自引用 duplicate_ref_record_id 置空，避免自 FK 顺序导致删除失败
    db.execute(
        update(DeviceRecord)
        .where(DeviceRecord.batch_id == batch_id)
        .values(duplicate_ref_record_id=None)
    )
    rows = db.execute(
        select(DeviceRecord).where(DeviceRecord.batch_id == batch_id)
    ).scalars().all()
    for r in rows:
        db.delete(r)
    db.flush()
    return len(rows)


# ---------------- v0.3 重复编码处理（F-23 / 18.3） ----------------
def apply_dup_handle(
    db: Session,
    record: DeviceRecord,
    dup_handle_status: str,
    remark: Optional[str],
    by_name: str,
    at: datetime,
) -> DeviceRecord:
    """写入重复处理结果。

    - relabeled/resolved：写 status/remark/by_name/at；
    - 回置 pending：清空 by_name/at，保留 remark（记录仍在待处理外、待复检按 18.2 管）。
    """
    record.dup_handle_status = dup_handle_status
    if dup_handle_status == "pending":
        record.dup_handle_by_name = None
        record.dup_handle_at = None

        # remark 可保留；若调用方显式传空则清空
        record.dup_handle_remark = remark
    else:
        record.dup_handle_by_name = by_name
        record.dup_handle_at = at
        record.dup_handle_remark = remark
    db.flush()
    return record


# ---------------- v0.3 待办（19.1，有效记录，口径与看板一致） ----------------
RECORD_TODO_TYPES = ("uncertain", "duplicate_code", "no_code", "damaged", "recheck")


def _is_todo(record: DeviceRecord, todo_type: str) -> bool:
    if todo_type == "uncertain":
        return record.status == "uncertain"
    if todo_type == "duplicate_code":
        return record.status == "duplicate_code" and record.dup_handle_status == "pending"
    if todo_type == "no_code":
        return record.status == "no_code"
    if todo_type == "damaged":
        return record.is_damaged == 1
    if todo_type == "recheck":
        return record.need_recheck == 1 or record.status == "uncertain"
    return False


def list_effective_by_batch(db: Session, batch_id: int) -> List[DeviceRecord]:
    """该批次全部有效记录（待办一次聚合用）。"""
    return list(db.execute(
        select(DeviceRecord).where(DeviceRecord.batch_id == batch_id, EFFECTIVE)
    ).scalars().all())


def todo_record_counts(db: Session, batch_id: int) -> dict:
    """一次扫描返回 5 类记录待办计数（分类允许重叠，各自独立）。"""
    counts = {t: 0 for t in RECORD_TODO_TYPES}
    for r in list_effective_by_batch(db, batch_id):
        for t in RECORD_TODO_TYPES:
            if _is_todo(r, t):
                counts[t] += 1
    return counts


def list_todo_records(
    db: Session, batch_id: int, todo_type: str, offset: int, limit: int
) -> tuple[List[DeviceRecord], int]:
    """某类记录待办明细分页（排序沿用 8.5 异常置顶、shot_at 倒序）。"""
    if todo_type not in RECORD_TODO_TYPES:
        return [], 0
    cond = []
    if todo_type == "uncertain":
        cond.append(DeviceRecord.status == "uncertain")
    elif todo_type == "duplicate_code":
        cond.append(DeviceRecord.status == "duplicate_code")
        cond.append(DeviceRecord.dup_handle_status == "pending")
    elif todo_type == "no_code":
        cond.append(DeviceRecord.status == "no_code")
    elif todo_type == "damaged":
        cond.append(DeviceRecord.is_damaged == 1)
    elif todo_type == "recheck":
        cond.append(or_(DeviceRecord.need_recheck == 1, DeviceRecord.status == "uncertain"))
    where = [DeviceRecord.batch_id == batch_id, EFFECTIVE] + cond
    total = db.execute(
        select(func.count(DeviceRecord.record_id)).where(*where)
    ).scalar_one()
    rows = db.execute(
        select(DeviceRecord).where(*where)
        .order_by(_TOP_ORDER.asc(), DeviceRecord.shot_at.desc())
        .offset(offset).limit(limit)
    ).scalars().all()
    return list(rows), int(total or 0)


# ---------------- v0.3 台账（20.1/20.2，软删记录/批次排除） ----------------
def ledger_coded_candidates(db: Session, keyword: str) -> List[DeviceRecord]:
    """有码：跨全部有效批次，asset_no 命中（相等/包含）或 asset_name 包含。"""
    from app.db.models.stocktake import Stocktake

    like = f"%{keyword}%"
    return list(db.execute(
        select(DeviceRecord)
        .join(Stocktake, Stocktake.batch_id == DeviceRecord.batch_id)
        .where(
            DeviceRecord.is_deleted == 0,
            Stocktake.is_deleted == 0,
            DeviceRecord.asset_no.isnot(None),
            DeviceRecord.asset_no != "",
            or_(DeviceRecord.asset_no.like(like), DeviceRecord.asset_name.like(like)),
        )
    ).scalars().all())


def ledger_nocode_candidates(db: Session, batch_id: int, keyword: str) -> List[DeviceRecord]:
    """无码：asset_type/asset_name 命中，仅在指定批次内（F-22 不追踪）。"""
    like = f"%{keyword}%"
    return list(db.execute(
        select(DeviceRecord).where(
            DeviceRecord.batch_id == batch_id,
            DeviceRecord.is_deleted == 0,
            or_(DeviceRecord.asset_no.is_(None), DeviceRecord.asset_no == ""),
            or_(DeviceRecord.asset_type.like(like), DeviceRecord.asset_name.like(like)),
        )
    ).scalars().all())


def ledger_history_rows(db: Session, asset_no: str) -> List[DeviceRecord]:
    """按编号取各批次全部有效记录（join stocktake，软删批次排除），倒序。"""
    from app.db.models.stocktake import Stocktake

    return list(db.execute(
        select(DeviceRecord)
        .join(Stocktake, Stocktake.batch_id == DeviceRecord.batch_id)
        .where(
            DeviceRecord.is_deleted == 0,
            Stocktake.is_deleted == 0,
            DeviceRecord.asset_no.isnot(None),
        )
        .order_by(DeviceRecord.shot_at.desc(), Stocktake.batch_date.desc())
    ).scalars().all())
