# -*- coding: utf-8 -*-
"""认领业务（api-contract 6.1~6.3、architecture 9）。"""
from __future__ import annotations

from datetime import datetime
from typing import List

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.response import (
    BusinessError,
    batch_closed,
    claim_conflict,
    not_found,
    param_error,
)
from app.db.models.room_claim import RoomClaim
from app.repositories import claim_repo, record_repo, room_repo
from app.services import batch_service, room_service  # noqa: F401


def _room_brief(room) -> dict:
    return {"room_id": room.room_id, "room_name": room.room_name}


def submit_claims(db: Session, body) -> dict:
    """6.1 提交/追加认领：本人幂等、他人冲突进 conflicts、全部冲突 4091。"""
    batch = batch_service.require_batch(db, body.batch_id)
    if batch.batch_type != "full_zone":
        raise param_error("只有集中盘点批次可以认领房间")
    batch_service.require_open(batch)

    if len(body.room_ids) != len(set(body.room_ids)):
        raise param_error("room_ids 不能重复")
    rooms = room_repo.get_by_ids(db, body.room_ids)
    rooms_by_id = {r.room_id: r for r in rooms}
    missing = [rid for rid in body.room_ids if rid not in rooms_by_id]
    if missing:
        raise not_found(f"房间不存在：{','.join(str(i) for i in missing)}")

    claimed: List[dict] = []
    conflicts: List[dict] = []

    for room_id in body.room_ids:
        active = claim_repo.get_active(db, body.batch_id, room_id)
        if active is not None:
            if active.claimer_name == body.claimer_name:
                # 本人已 active：幂等跳过
                continue
            conflicts.append({
                "room_id": room_id,
                "room_name": rooms_by_id[room_id].room_name,
                "claimer_name": active.claimer_name,
            })
            continue
        claim = RoomClaim(
            batch_id=body.batch_id,
            room_id=room_id,
            claim_type="zone",
            claimer_name=body.claimer_name,
            status="active",
        )
        # 每个房间独立保存点：单个并发冲突不影响本请求内已成功的认领
        try:
            with db.begin_nested():
                claim_repo.add(db, claim)
                db.flush()
        except IntegrityError:
            # 并发后到：uk_claim_active 兜底，回滚保存点后重查
            active = claim_repo.get_active(db, body.batch_id, room_id)
            if active is not None and active.claimer_name != body.claimer_name:
                conflicts.append({
                    "room_id": room_id,
                    "room_name": rooms_by_id[room_id].room_name,
                    "claimer_name": active.claimer_name,
                })
                continue
            if active is None:
                raise
        claimed.append({
            "room_id": room_id,
            "room_name": rooms_by_id[room_id].room_name,
        })

    if not claimed and conflicts:
        raise claim_conflict(
            data={"claimed": [], "conflicts": conflicts}
        )
    db.commit()
    return {"claimed": claimed, "conflicts": conflicts}


def my_rooms(db: Session, batch_id: int, claimer_name: str) -> dict:
    """6.2 我的房间（带计数与提交状态）。"""
    claims = claim_repo.list_active_by_claimer(db, batch_id, claimer_name)
    rooms = room_repo.get_by_ids(db, [c.room_id for c in claims])
    rooms_by_id = {r.room_id: r for r in rooms}
    aggregates = record_repo.room_aggregates(db, batch_id)

    items = []
    for claim in claims:
        room = rooms_by_id.get(claim.room_id)
        if room is None:
            continue
        agg = aggregates.get(claim.room_id, {})
        state = _derive_room_state(claim, agg)
        items.append({
            "claim_id": claim.claim_id,
            "room_id": room.room_id,
            "room_name": room.room_name,
            "room_no": room.room_no,
            "room_type": room.room_type,
            "floor": room.floor,
            "status": claim.status,
            "claimed_at": claim.claimed_at.strftime("%Y-%m-%d %H:%M:%S"),
            "room_state": state,
            "total_count": agg.get("total_count", 0),
            "uncertain_count": agg.get("uncertain_count", 0),
            "no_code_count": agg.get("no_code_count", 0),
            "damaged_count": agg.get("damaged_count", 0),
            "duplicate_count": agg.get("duplicate_count", 0),
            "recheck_count": agg.get("recheck_count", 0),
            "submitted_at": _fmt_dt(agg.get("submitted_at")),
        })
    return {"items": items}


def _fmt_dt(value):
    if value is None:
        return None
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _derive_room_state(claim: RoomClaim, agg: dict) -> str:
    """房间状态（architecture 7.1）：有认领 + 记录推导。"""
    total = agg.get("total_count", 0)
    if total == 0 or agg.get("submitted_at") is None:
        return "claimed"
    if agg.get("recheck_count", 0) > 0:
        return "submitted_recheck"
    return "submitted"


def reassign(db: Session, body) -> dict:
    """6.3 改派：同事务旧行 reassigned + 插新 active 行。"""
    batch = batch_service.require_batch(db, body.batch_id)
    batch_service.require_open(batch)
    room = room_repo.get_by_id(db, body.room_id)
    if room is None:
        raise not_found("房间不存在")
    old = claim_repo.get_active(db, body.batch_id, body.room_id)
    if old is None:
        raise not_found("该房间当前没有 active 认领，无法改派")
    now = datetime.now()
    old.status = "reassigned"
    old.reassigned_to_name = body.new_claimer_name
    old.reassigned_by_name = body.operator_name
    old.reassigned_at = now
    new_claim = RoomClaim(
        batch_id=body.batch_id,
        room_id=body.room_id,
        claim_type="zone",
        claimer_name=body.new_claimer_name,
        status="active",
    )
    claim_repo.add(db, new_claim)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise claim_conflict("改派失败：房间已被他人认领")
    db.commit()
    db.refresh(new_claim)
    from app.services.serializers import claim_to_dict
    return claim_to_dict(new_claim)
