# -*- coding: utf-8 -*-
"""提交与消息预览（api-contract 9.1~9.3、architecture 7.1/8.2）。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.core.response import (
    BusinessError,
    not_found,
    param_error,
)
from app.db.models.room import Room
from app.repositories import record_repo, room_repo
from app.services import batch_service, message_service, permission_service


def _get_room(db: Session, room_id: int) -> Room:
    room = room_repo.get_by_id(db, room_id)
    if room is None:
        raise not_found("房间不存在")
    return room


def _pending_counts(records: list) -> dict:
    """未处理项：服务端可识别的只有 uncertain（无码记录保存时已三必填）。"""
    uncertain = sum(1 for r in records if r.status == "uncertain")
    total = len(records)
    return {
        "uncertain_count": uncertain,
        "no_code_incomplete_count": 0,
        "total_count": total,
        "can_commit_without_force": uncertain == 0 and total >= 1,
    }


def pending(db: Session, room_id: int, batch_id: int, operator_name: str) -> dict:
    """9.1 未处理项检查。"""
    _get_room(db, room_id)
    records = record_repo.list_room_records(db, batch_id, room_id)
    data = _pending_counts(records)
    return data


def preview(db: Session, body) -> dict:
    """9.2 提交预览：纯生成、不写状态，可多房间。"""
    batch = batch_service.require_batch(db, body.batch_id)
    items = []
    for room_id in body.room_ids:
        room = room_repo.get_by_id(db, room_id)
        if room is None:
            raise not_found(f"房间不存在：{room_id}")
        records = record_repo.list_room_records_sorted(db, body.batch_id, room_id)
        items.append(message_service.build_message(records, room, body.photographer_role))
    return {"items": items}


def submit_room(db: Session, room_id: int, body) -> dict:
    """9.3 房间提交（逐间）。"""
    room = _get_room(db, room_id)
    batch = batch_service.require_batch(db, body.batch_id)
    permission_service.assert_submit_permission(
        db, batch, room, body.photographer_role, body.photographer_name
    )

    records = record_repo.list_room_records(db, body.batch_id, room_id)
    if not records:
        # 空房间不提交（architecture 7.1：空房间不用清点，N≥1 才生成文案）
        raise param_error("房间还没有清点记录，无法提交")

    pending_data = _pending_counts(records)
    if not body.force and pending_data["uncertain_count"] > 0:
        n = pending_data["uncertain_count"]
        message = f"还有 {n} 项未处理：待确认 {n} / 无码待补全 0 / 识别失败 0"
        raise BusinessError(
            4001,
            message,
            data={
                "uncertain_count": pending_data["uncertain_count"],
                "no_code_incomplete_count": 0,
            },
        )

    now = datetime.now()
    # force=true：仍 uncertain 的记录置 need_recheck=1（状态保持 uncertain）
    if body.force:
        for r in records:
            if r.status == "uncertain":
                r.need_recheck = 1
    # 提交事务：回写 submitted_at 与 room_name_snapshot；冗余房间字段一并刷新
    for r in records:
        r.submitted_at = now
        r.room_name_snapshot = room.room_name
        r.room_no = room.room_no
        r.room_type = room.room_type
        r.floor = room.floor
    db.commit()

    message = message_service.build_message(records, room, body.photographer_role)
    recheck = sum(1 for r in records if r.need_recheck == 1)
    return {
        "room_id": room_id,
        "submitted_at": now.strftime("%Y-%m-%d %H:%M:%S"),
        "recheck_count": recheck,
        "message": message,
    }
