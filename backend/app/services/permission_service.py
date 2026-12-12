# -*- coding: utf-8 -*-
"""写操作统一权限校验（批次 closed、认领/归属、H5 当天本人、PC 后台）。"""
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from app.core.response import (
    BusinessError,
    CODE_FORBIDDEN,
    CODE_STATUS_NOT_ALLOWED,
    batch_closed,
    forbidden,
    status_not_allowed,
)
from app.db.models.device_record import DeviceRecord
from app.db.models.room import Room
from app.db.models.stocktake import Stocktake
from app.repositories import claim_repo
from app.services import batch_service


def assert_room_photograph(
    db: Session,
    batch: Stocktake,
    room: Room,
    photographer_role: str,
    photographer_name: str,
) -> None:
    """上传/建记录前置校验：批次开放，技术为本人认领，店长为长期负责人。"""
    batch_service.require_open(batch)
    if photographer_role == "tech":
        active = claim_repo.get_active(db, batch.batch_id, room.room_id)
        if active is None or active.claimer_name != photographer_name:
            raise forbidden("该房间不是你认领的，无法拍照")
        return
    if photographer_role == "store_manager":
        if room.owner_store_manager != photographer_name:
            raise forbidden("该房间不是你长期负责的房间")
        return None
    raise BusinessError(4000, "photographer_role 只能为 tech 或 store_manager")


def assert_submit_permission(
    db: Session,
    batch: Stocktake,
    room: Room,
    role: str,
    name: str,
) -> None:
    """9.3 提交权限：技术须 active 认领人；店长须 owner。"""
    batch_service.require_open(batch)
    if role == "tech":
        active = claim_repo.get_active(db, batch.batch_id, room.room_id)
        if active is None or active.claimer_name != name:
            raise forbidden("该房间不是你认领的，无法提交")
    elif role == "store_manager":
        if room.owner_store_manager != name:
            raise forbidden("该房间不是你长期负责的房间")
    else:
        raise BusinessError(4000, "photographer_role 只能为 tech 或 store_manager")


def check_record_edit_permission(
    db: Session,
    record: DeviceRecord,
    batch: Stocktake,
    operator_name: str,
    is_admin: bool,
) -> None:
    """8.6/8.7 编辑/损坏权限（H5 当天本人；PC 后台不限；closed 一律 4230）。"""
    batch_service.require_open(batch)
    if is_admin:
        return
    if record.photographer_name != operator_name:
        raise forbidden("只能操作本人拍摄的记录")
    if batch.batch_date != date.today():
        raise status_not_allowed("该记录已非当天，H5 不可修改，请走 PC 补录")


def check_record_delete_permission(
    db: Session,
    record: DeviceRecord,
    batch: Stocktake,
    operator_name: str,
    is_admin: bool,
) -> None:
    """8.8 软删除：当天本人可删除误登的无码设备，其余记录提交后由后台处理。"""
    batch_service.require_open(batch)
    if is_admin:
        return
    if record.submitted_at is not None and record.status != "no_code":
        raise status_not_allowed("该记录已提交，H5 不可删除，请走 PC 后台")
    if record.photographer_name != operator_name:
        raise forbidden("只能删除本人拍摄的记录")
    if batch.batch_date != date.today():
        raise status_not_allowed("隔天记录请走 PC 后台删除")
