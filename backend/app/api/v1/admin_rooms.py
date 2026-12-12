# -*- coding: utf-8 -*-
"""后台房间管理（api-contract 5.2~5.7，均需 admin；v0.3 增 17.1/18.1）。"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request
from starlette.concurrency import run_in_threadpool

from app.core.deps import get_db, pagination, require_admin
from app.core.response import BusinessError, envelope
from app.schemas.admin_record import ManualCreateRequest
from app.schemas.room import BatchDisableBody, EnabledBody, RoomBody
from app.services import record_service, room_detail_service, room_service

router = APIRouter(
    prefix="/admin/rooms",
    tags=["后台-房间"],
    dependencies=[Depends(require_admin)],
)


def _read_upload(file: UploadFile) -> bytes:
    return file.file.read()


def _to_int(value) -> Optional[int]:
    """表单字符串 → int；空串/None 视为未传。"""
    if value is None or value == "":
        return None
    return int(value)


def _is_upload(value) -> bool:
    """request.form() 的文件字段为 Starlette UploadFile（与 FastAPI UploadFile 可能不同类），
    用鸭子类型判定且要求有文件名。"""
    return bool(getattr(value, "filename", None)) and hasattr(value, "read")


def _parse_manual_form(form) -> dict:
    """18.1 multipart/form-data 归一化（主照片 file、损坏照片 damage_files 均可空）。"""
    file = form.get("file")
    if not _is_upload(file):
        file_blob = None
    else:
        file_blob = (_read_upload(file), file.filename, file.content_type)

    damage_blobs: list = []
    for f in form.getlist("damage_files"):
        if _is_upload(f):
            damage_blobs.append((_read_upload(f), f.filename, f.content_type))

    return {
        "content_kind": "multipart",
        "batch_id": _to_int(form.get("batch_id")),
        "asset_no": form.get("asset_no"),
        "asset_type": form.get("asset_type"),
        "asset_name": form.get("asset_name"),
        "brand": form.get("brand"),
        "sku": form.get("sku"),
        "is_damaged": _to_int(form.get("is_damaged")) or 0,
        "damage_desc": form.get("damage_desc"),
        "operator_name": form.get("operator_name"),
        "file": file_blob,
        "damage_files": damage_blobs,
    }


@router.get("")
def list_rooms(
    room_type: Optional[str] = Query(default=None),
    floor: Optional[int] = Query(default=None),
    enabled: Optional[int] = Query(default=None),
    keyword: Optional[str] = Query(default=None),
    page=Depends(pagination),
    db=Depends(get_db),
):
    """5.2 后台房间列表（筛选 + 搜索）。"""
    data = room_service.admin_list(
        db, room_type, floor, enabled, keyword, page.page, page.page_size
    )
    return envelope(data=data)


@router.get("/{room_id}")
def room_detail(room_id: int, db=Depends(get_db)):
    """5.3 房间详情。"""
    return envelope(data=room_service.admin_detail(db, room_id))


@router.get("/{room_id}/detail")
def room_drill_detail(
    room_id: int,
    batch_id: Optional[int] = Query(default=None, description="缺省取当天集中盘点批次"),
    page=Depends(pagination),
    db=Depends(get_db),
):
    """17.1 房间详情 drill-down（停用房间可查；计数/状态与看板同口径，明细分页）。"""
    data = room_detail_service.get_detail(
        db, room_id, batch_id, page.page, page.page_size
    )
    return envelope(data=data)


@router.post("/{room_id}/records")
async def admin_create_room_record(room_id: int, request: Request, db=Depends(get_db)):
    """18.1 后台手动新增设备（支持 multipart/form-data 带照片 与 application/json 纯文本）。"""
    content_type = (request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        # 纯文本表单字段可能被客户端发成 urlencoded；request.form() 两种都能解析
        form = await request.form()
        payload = _parse_manual_form(form)
    elif "application/json" in content_type:
        raw = await request.json()
        body = ManualCreateRequest.model_validate(raw)
        payload = body.model_dump()
        payload["content_kind"] = "json"
        payload["file"] = None
        payload["damage_files"] = []
    else:
        raise BusinessError(
            4000, "Content-Type 必须为 application/json 或 multipart/form-data"
        )
    # 同步 SQLAlchemy 会话放入线程池执行，避免阻塞事件循环（ORM 仍为同步）
    data = await run_in_threadpool(
        record_service.admin_create_manual, db, room_id, payload
    )
    return envelope(data=data)


@router.post("")
def create_room(body: RoomBody, db=Depends(get_db)):
    """5.4 新增房间。"""
    return envelope(data=room_service.create_room(db, body))


@router.put("/{room_id}")
def update_room(room_id: int, body: RoomBody, db=Depends(get_db)):
    """5.5 全量编辑房间。"""
    return envelope(data=room_service.update_room(db, room_id, body))


@router.post("/{room_id}/enabled")
def set_room_enabled(room_id: int, body: EnabledBody, db=Depends(get_db)):
    """5.6 单个启用/停用。"""
    return envelope(data=room_service.set_enabled(db, room_id, body.enabled))


@router.post("/batch-disable")
def batch_disable_rooms(body: BatchDisableBody, db=Depends(get_db)):
    """5.6 批量停用跳号房间。"""
    return envelope(data=room_service.batch_disable(db, body.room_ids))


@router.delete("/{room_id}")
def delete_room(
    room_id: int,
    force: int = Query(default=0),
    scope: Optional[str] = Query(default=None),
    batch_id: Optional[int] = Query(default=None),
    db=Depends(get_db),
):
    """5.7 删除房间（v0.3.1 强制级联软删）。

    空房物理删；非空 force≠1 → 4093；force=1&scope=current_batch|all_history → 级联软删。
    """
    data = room_service.delete_room(db, room_id, force, scope, batch_id)
    return envelope(data=data)
