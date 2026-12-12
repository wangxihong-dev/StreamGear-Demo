# -*- coding: utf-8 -*-
"""看板与后台记录总览（api-contract 10.1~10.3）。"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.response import not_found
from app.db.models.room import Room
from app.repositories import claim_repo, record_repo, room_repo
from app.services import batch_service
from app.services.serializers import record_to_dict


def _state_from_agg(agg: dict, has_active_claim: bool) -> str:
    """房间状态由记录推导（database.md 第 10 节、architecture 7.1）。"""
    return room_state_from(agg, has_active_claim)


def room_state_from(agg: dict, has_active_claim: bool) -> str:
    """看板/8.5/17.1/19.1 共用的房间状态推导（唯一实现，不得在各接口另写一套）。

    - 无 active 认领（或 daily 无记录）→ unclaimed；
    - 有认领但无有效记录/未提交 → claimed；
    - 有 need_recheck=1 且已提交 → submitted_recheck；
    - 否则 → submitted。
    """
    total = agg.get("total_count", 0)
    if not has_active_claim:
        return "unclaimed"
    if total == 0 or agg.get("submitted_at") is None:
        return "claimed"
    if agg.get("recheck_count", 0) > 0:
        return "submitted_recheck"
    return "submitted"


def room_summary(db: Session, batch_id: int, room_id: int) -> dict:
    """单房间在某批次的异常计数 + 最大提交时间（看板/8.5/17.1/19.1 共用）。

    口径与看板逐行一致：计数只统计有效记录（is_deleted=0），
    submitted_at 取该房间该批次有效记录的最大提交时间（未提交为 None）。
    """
    stats = record_repo.count_room_stats(db, batch_id, room_id)
    stats["submitted_at"] = record_repo.latest_submitted_at(db, batch_id, room_id)
    return stats


def _row(room: Room, claim, agg: dict, state: str, claimer_name=None) -> dict:
    return {
        "room_id": room.room_id,
        "room_name": room.room_name,
        "room_no": room.room_no,
        "room_type": room.room_type,
        "floor": room.floor,
        "claimer_name": claim.claimer_name if claim else claimer_name,
        "claim_status": claim.status if claim else None,
        "room_state": state,
        "device_count": agg.get("total_count", 0),
        "uncertain_count": agg.get("uncertain_count", 0),
        "no_code_count": agg.get("no_code_count", 0),
        "damaged_count": agg.get("damaged_count", 0),
        "duplicate_count": agg.get("duplicate_count", 0),
        "recheck_count": agg.get("recheck_count", 0),
        "submitted_at": agg["submitted_at"].strftime("%Y-%m-%d %H:%M:%S")
        if agg.get("submitted_at") else None,
    }


def batch_room_rows(db: Session, batch) -> list[dict]:
    """某批次看板房间行（未筛选），10.1 / 19.1 / 21.1 共用同一套房间集合与状态口径。

    full_zone：启用房间 ∪ 本批次有认领/记录的停用房间，状态看 active 认领；
    daily：按有数据的房间聚合，无认领维度，状态由记录推导，claimer_name 取拍照人。
    """
    aggregates = record_repo.room_aggregates(db, batch.batch_id)
    used_rooms = room_repo.rooms_with_any_usage_for_batch(db, batch.batch_id)
    rows: list[dict] = []

    if batch.batch_type == "full_zone":
        rooms = room_repo.list_enabled(db)
        room_map = {r.room_id: r for r in rooms}
        # 停用房间但本批次有认领/记录也要显示
        for rid in used_rooms:
            if rid not in room_map:
                room = room_repo.get_by_id(db, rid)
                if room is not None:
                    room_map[rid] = room
        claims = {c.room_id: c for c in claim_repo.list_all_active(db, batch.batch_id)}
        for rid, room in sorted(
            room_map.items(), key=lambda kv: (kv[1].floor or 0, kv[1].room_no or "", kv[0])
        ):
            claim = claims.get(rid)
            agg = aggregates.get(rid, {})
            state = room_state_from(agg, claim is not None)
            rows.append(_row(room, claim, agg, state))
    else:
        # daily：无认领维度，按房间记录聚合，claimer_name 取拍照人
        for rid in sorted(used_rooms):
            room = room_repo.get_by_id(db, rid)
            if room is None:
                continue
            agg = aggregates.get(rid, {})
            room_records = record_repo.list_room_records(db, batch.batch_id, rid)
            photographers = sorted({r.photographer_name for r in room_records})
            name = photographers[0] if photographers else None
            state = room_state_from(agg, agg.get("total_count", 0) > 0)
            rows.append(_row(room, None, agg, state, claimer_name=name))
    return rows


def dashboard(
    db: Session,
    batch_id: Optional[int],
    room_type: Optional[str],
    floor: Optional[int],
    claimer_name: Optional[str],
    keyword: Optional[str],
) -> dict:
    # batch_id 缺省取当天 full_zone
    if batch_id is None:
        today_batch = batch_service.get_current(db, "full_zone")
        if today_batch is None:
            return {"batch_id": None, "batch_type": "full_zone", "rows": [],
                    "owner_summary": [],
                    "totals": {"rooms": 0, "claimed_rooms": 0, "submitted_rooms": 0,
                               "devices": 0, "no_code": 0, "damaged": 0,
                               "duplicate": 0, "recheck": 0}}
        batch = today_batch
    else:
        batch = batch_service.require_batch(db, batch_id)

    rows = batch_room_rows(db, batch)

    # 筛选
    if room_type:
        rows = [r for r in rows if r["room_type"] == room_type]
    if floor is not None:
        rows = [r for r in rows if r["floor"] == floor]
    if claimer_name:
        rows = [r for r in rows if r["claimer_name"] == claimer_name]
    if keyword:
        rows = [r for r in rows if keyword in (r["room_name"] or "")]

    # 负责人汇总
    owner_summary_map: dict[str, dict] = {}
    for r in rows:
        if not r["claimer_name"]:
            continue
        s = owner_summary_map.setdefault(
            r["claimer_name"], {"claimer_name": r["claimer_name"],
                                "claimed_rooms": 0, "submitted_rooms": 0}
        )
        s["claimed_rooms"] += 1
        if r["room_state"] in ("submitted", "submitted_recheck"):
            s["submitted_rooms"] += 1

    totals = {
        "rooms": len(rows),
        "claimed_rooms": sum(1 for r in rows if r["claimer_name"]),
        "submitted_rooms": sum(
            1 for r in rows if r["room_state"] in ("submitted", "submitted_recheck")
        ),
        "devices": sum(r["device_count"] for r in rows),
        "no_code": sum(r["no_code_count"] for r in rows),
        "damaged": sum(r["damaged_count"] for r in rows),
        "duplicate": sum(r["duplicate_count"] for r in rows),
        "recheck": sum(r["recheck_count"] for r in rows),
    }

    return {
        "batch_id": batch.batch_id,
        "batch_type": batch.batch_type,
        "rows": rows,
        "owner_summary": sorted(owner_summary_map.values(), key=lambda x: x["claimer_name"]),
        "totals": totals,
    }


def recheck_records(db: Session, batch_id: Optional[int], room_id: Optional[int],
                    page: int, page_size: int) -> dict:
    """10.2 待补录筛选。"""
    rows, total = record_repo.list_recheck(
        db, batch_id, room_id, (page - 1) * page_size, page_size
    )
    return {
        "page": page, "page_size": page_size, "total": total,
        "items": [record_to_dict(r) for r in rows],
    }


def admin_records(
    db: Session,
    batch_id: Optional[int],
    room_id: Optional[int],
    status: Optional[str],
    is_damaged: Optional[int],
    photographer_name: Optional[str],
    include_deleted: bool,
    page: int,
    page_size: int,
) -> dict:
    """10.3 后台记录总览。"""
    rows, total = record_repo.admin_list(
        db, batch_id, room_id, status, is_damaged, photographer_name,
        include_deleted, (page - 1) * page_size, page_size,
    )
    # 当前房间名（软删除/未提交都需要）
    room_ids = sorted({r.room_id for r in rows})
    room_map = {r.room_id: r for r in room_repo.get_by_ids(db, room_ids)}
    items = []
    for r in rows:
        room = room_map.get(r.room_id)
        items.append(record_to_dict(r, room.room_name if room else None))
    return {"page": page, "page_size": page_size, "total": total, "items": items}
