# -*- coding: utf-8 -*-
"""店长长期负责房间（api-contract 7.1、7.2）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_db
from app.core.response import envelope
from app.schemas.manager import ManagerRoomsSaveBody
from app.services import manager_service

router = APIRouter(tags=["店长房间"])


@router.get("/manager-rooms")
def list_manager_rooms(
    store_manager_name: str = Query(...),
    db=Depends(get_db),
):
    """7.1 查询店长长期负责房间。"""
    data = manager_service.list_manager_rooms(db, store_manager_name)
    return envelope(data=data)


@router.put("/manager-rooms")
def save_manager_rooms(body: ManagerRoomsSaveBody, db=Depends(get_db)):
    """7.2 全量覆盖保存店长负责房间。"""
    data = manager_service.save_manager_rooms(db, body)
    return envelope(data=data)
