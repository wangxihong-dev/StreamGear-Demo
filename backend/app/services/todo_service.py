# -*- coding: utf-8 -*-
"""19.1 异常待办工作台（F-21，场景 39/AT-107~AT-109）。

六类待办一次聚合；计数、房间状态、submitted_at 全部复用看板同一套函数
（dashboard_service.batch_room_rows / room_state_from、record_repo），不另写一套。
分类允许重叠；记录类异常置顶、shot_at 倒序，unsubmitted 为房间维度。
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.response import BusinessError, fmt_datetime, param_error
from app.repositories import record_repo, room_repo
from app.schemas.todo import ALL_TODO_TYPES
from app.services import batch_service, dashboard_service
from app.services.serializers import photo_url

# 计数键顺序（api-contract 19.1）
RECORD_TYPES = record_repo.RECORD_TODO_TYPES
ALL_TYPES = ALL_TODO_TYPES
UNSUBMITTED_STATES = ("unclaimed", "claimed")


def _empty(batch_id: Optional[int], todo_type: Optional[str], page: int, page_size: int) -> dict:
    return {
        "batch_id": batch_id,
        "counts": {t: 0 for t in ALL_TYPES},
        "type": todo_type,
        "page": page,
        "page_size": page_size,
        "total": 0,
        "items": [],
    }


def _record_item(rec, room_name: Optional[str], todo_type: str, batch_id: int) -> dict:
    """记录类待办条目（按类型用不到的字段置 null）。"""
    is_dup = rec.status == "duplicate_code"
    return {
        "todo_type": todo_type,
        "room_id": rec.room_id,
        "room_name": rec.room_name_snapshot or room_name,
        "record_id": rec.record_id,
        "asset_no": rec.asset_no,
        "asset_type": rec.asset_type,
        "asset_name": rec.asset_name,
        "status": rec.status,
        "is_damaged": rec.is_damaged,
        "photographer_name": rec.photographer_name,
        "shot_at": fmt_datetime(rec.shot_at),
        "tag_thumb_url": photo_url(rec.tag_thumb_path),
        "duplicate_ref_room": rec.duplicate_ref_room if is_dup else None,
        "dup_handle_status": rec.dup_handle_status if is_dup else None,
        "jump": {"batch_id": batch_id, "room_id": rec.room_id,
                 "record_id": rec.record_id},
    }


def _unsubmitted_item(row: dict, batch_id: int) -> dict:
    """unsubmitted 房间维度条目。"""
    return {
        "todo_type": "unsubmitted",
        "room_id": row["room_id"],
        "room_name": row["room_name"],
        "room_state": row["room_state"],
        "claimer_name": row["claimer_name"],
        "device_count": row["device_count"],
        "submitted_at": row["submitted_at"],
        "jump": {"batch_id": batch_id, "room_id": row["room_id"], "record_id": None},
    }


def unsubmitted_room_rows(db: Session, batch) -> list[dict]:
    """某批次 room_state ∈（unclaimed, claimed）的看板房间行（19.1 / 21.1 共用）。"""
    rows = dashboard_service.batch_room_rows(db, batch)
    return [r for r in rows if r["room_state"] in UNSUBMITTED_STATES]


def list_todos(
    db: Session,
    batch_id: Optional[int],
    todo_type: Optional[str],
    page: int,
    page_size: int,
) -> dict:
    # batch_id 缺省取当天集中盘点；当天无 full_zone 时 counts 全 0、items 空
    if batch_id is None:
        batch = batch_service.get_current(db, "full_zone")
        if batch is None:
            return _empty(None, todo_type, page, page_size)
    else:
        batch = batch_service.require_batch(db, batch_id)  # 不存在/软删 → 4040

    counts = record_repo.todo_record_counts(db, batch.batch_id)
    unsub = unsubmitted_room_rows(db, batch)
    counts["unsubmitted"] = len(unsub)

    data = {
        "batch_id": batch.batch_id,
        "counts": {t: counts[t] for t in ALL_TYPES},
        "type": todo_type,
        "page": page,
        "page_size": page_size,
        "total": 0,
        "items": [],
    }

    # type 不传只返 counts
    if todo_type is None:
        return data
    if todo_type not in ALL_TYPES:
        raise BusinessError(4000, f"无效的待办类型：{todo_type}")

    if todo_type == "unsubmitted":
        data["total"] = len(unsub)
        page_rows = unsub[(page - 1) * page_size: page * page_size]
        data["items"] = [_unsubmitted_item(r, batch.batch_id) for r in page_rows]
        return data

    # 记录类
    rows, total = record_repo.list_todo_records(
        db, batch.batch_id, todo_type, (page - 1) * page_size, page_size
    )
    room_ids = sorted({r.room_id for r in rows})
    room_map = {r.room_id: r for r in room_repo.get_by_ids(db, room_ids)}
    data["total"] = total
    data["items"] = [
        _record_item(
            r,
            room_map[r.room_id].room_name if r.room_id in room_map else None,
            todo_type,
            batch.batch_id,
        )
        for r in rows
    ]
    return data
