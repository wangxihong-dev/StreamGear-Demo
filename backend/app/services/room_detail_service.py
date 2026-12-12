# -*- coding: utf-8 -*-
"""17.1 后台房间详情（F-18，看板/房间列表 drill-down）。

计数、room_state、submitted_at 与 10.1 看板/8.5 列表共用同一套聚合函数
（dashboard_service.room_state_from / room_summary、record_repo），不另写一套。
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.response import fmt_date, fmt_datetime, not_found
from app.repositories import claim_repo, record_repo, room_repo
from app.services import batch_service, dashboard_service
from app.services.serializers import record_to_dict


# 无批次时的空汇总（计数全 0）
_EMPTY_SUMMARY = {
    "total_count": 0,
    "uncertain_count": 0,
    "no_code_count": 0,
    "damaged_count": 0,
    "duplicate_count": 0,
    "recheck_count": 0,
}


def _room_card(room) -> dict:
    """17.1 room 主数据子集（停用房间也可查；不含 created_at/updated_at）。"""
    return {
        "room_id": room.room_id,
        "room_name": room.room_name,
        "room_no": room.room_no,
        "room_type": room.room_type,
        "floor": room.floor,
        "owner_store_manager": room.owner_store_manager,
        "enabled": room.enabled,
        "remark": room.remark,
    }


def _batch_card(batch) -> dict:
    """17.1 batch 子集。"""
    return {
        "batch_id": batch.batch_id,
        "batch_type": batch.batch_type,
        "batch_name": batch.batch_name,
        "batch_date": fmt_date(batch.batch_date),
        "status": batch.status,
    }


def _claim_card(claim) -> dict:
    """17.1 当前 active 认领子集。"""
    if claim is None:
        return None
    return {
        "claim_id": claim.claim_id,
        "claim_type": claim.claim_type,
        "claimer_name": claim.claimer_name,
        "status": claim.status,
        "claimed_at": fmt_datetime(claim.claimed_at),
    }


def get_detail(
    db: Session,
    room_id: int,
    batch_id: Optional[int],
    page: int,
    page_size: int,
) -> dict:
    """房间详情：主数据 + 当前批次 active 认领 + 状态 + 异常计数 + 有效明细分页。"""
    room = room_repo.get_by_id(db, room_id)
    if room is None:
        raise not_found("房间不存在")  # 4040（停用房间可查，不存在才报错）

    # batch_id 缺省取当天集中盘点；显式传不存在/软删批次 → require_batch 抛 4040
    if batch_id is None:
        batch = batch_service.get_current(db, "full_zone")
    else:
        batch = batch_service.require_batch(db, batch_id)

    # 当天无 full_zone（或未指定批次）：房间信息照常返回、明细为空
    if batch is None:
        return {
            "room": _room_card(room),
            "batch": None,
            "batch_id": None,
            "claim": None,
            "room_state": "unclaimed",
            "submitted_at": None,
            "summary": dict(_EMPTY_SUMMARY),
            "page": page,
            "page_size": page_size,
            "total": 0,
            "items": [],
        }

    # 当前 active 认领（daily 批次、已释放/未认领为 None）
    claim = claim_repo.get_active(db, batch.batch_id, room_id)

    # 计数 + 最大提交时间（看板/8.5/19.1 同一套函数）
    summary = dashboard_service.room_summary(db, batch.batch_id, room_id)

    # room_state 与 10.1 看板逐行口径一致：full_zone 看 active 认领；daily 由记录推导
    if batch.batch_type == "full_zone":
        state = dashboard_service.room_state_from(summary, claim is not None)
    else:
        state = dashboard_service.room_state_from(
            summary, summary.get("total_count", 0) > 0
        )

    # 有效明细分页（异常置顶、shot_at 倒序，同 8.5）
    rows, total = record_repo.list_room_records_paged(
        db, batch.batch_id, room_id,
        (page - 1) * page_size, page_size,
    )
    items = [record_to_dict(r, room.room_name) for r in rows]

    return {
        "room": _room_card(room),
        "batch": _batch_card(batch),
        "batch_id": batch.batch_id,
        "claim": _claim_card(claim),
        "room_state": state,
        "submitted_at": fmt_datetime(summary.get("submitted_at")),
        "summary": {
            "total_count": summary["total_count"],
            "uncertain_count": summary["uncertain_count"],
            "no_code_count": summary["no_code_count"],
            "damaged_count": summary["damaged_count"],
            "duplicate_count": summary["duplicate_count"],
            "recheck_count": summary["recheck_count"],
        },
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": items,
    }
