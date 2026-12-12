# -*- coding: utf-8 -*-
"""店长长期负责房间（api-contract 7.1~7.2，单字段、全量覆盖）。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.response import not_found
from app.db.models.room import Room
from app.repositories import room_repo


def list_manager_rooms(db: Session, store_manager_name: str) -> dict:
    """7.1 按姓名精确查询店长负责房间（enabled=1）。"""
    rooms = room_repo.list_for_owner(db, store_manager_name)
    return {"items": [
        {
            "room_id": room.room_id,
            "room_name": room.room_name,
            "room_type": room.room_type,
            "floor": room.floor,
        }
        for room in rooms
    ]}


def save_manager_rooms(db: Session, body) -> dict:
    """7.2 全量覆盖：选中房间置该店长；其原负责但不在名单中的房间置空。"""
    rooms = room_repo.get_by_ids(db, body.room_ids)
    if len(rooms) != len(set(body.room_ids)):
        raise not_found("room_ids 含不存在或重复的房间")

    saved_room_ids = sorted(body.room_ids)
    overwritten = []

    # 目标房间原登记在其他店长名下 → 覆盖提示
    for room in rooms:
        if room.owner_store_manager and room.owner_store_manager != body.store_manager_name:
            overwritten.append({
                "room_id": room.room_id,
                "room_name": room.room_name,
                "from_name": room.owner_store_manager,
            })
        room.owner_store_manager = body.store_manager_name

    # 原属于该店长、本次未选中的房间 → 置空
    old_rooms = room_repo.list_for_owner(db, body.store_manager_name)
    keep = set(body.room_ids)
    for room in old_rooms:
        if room.room_id not in keep:
            room.owner_store_manager = None

    db.commit()
    return {"saved_room_ids": saved_room_ids, "overwritten": overwritten}
