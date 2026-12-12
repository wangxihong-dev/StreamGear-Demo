# -*- coding: utf-8 -*-
"""v0.3 后台设备管理（api-contract 18.2 编辑补全、18.3 重复处理，均需 admin）。

H5 8.6/8.7/8.8 契约保持不变，仍在 records.py；本文件只挂 PC 后台超集接口。
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from app.core.deps import get_db, require_admin
from app.core.response import BusinessError, envelope
from app.schemas.admin_record import AdminUpdateRequest, DupHandleRequest
from app.services import record_service

router = APIRouter(
    prefix="/admin/records",
    tags=["后台-设备"],
    dependencies=[Depends(require_admin)],
)


def _is_upload(value) -> bool:
    return bool(getattr(value, "filename", None)) and hasattr(value, "read")


def _to_int(value):
    if value is None or value == "":
        return None
    return int(value)


def _read_upload(file) -> bytes:
    return file.file.read()


def _parse_keep_urls(form):
    """keep_damage_urls：字段缺省→None（全保留）；空数组→[]（全清空）；
    支持 JSON 字符串或多值表单。"""
    raw = form.getlist("keep_damage_urls")
    if not raw:
        return None
    if len(raw) == 1 and isinstance(raw[0], str) and raw[0].strip().startswith("["):
        try:
            parsed = json.loads(raw[0])
            return [u for u in (parsed or []) if u]
        except (ValueError, TypeError):
            return [u for u in raw if u]
    return [u for u in raw if u]


def _parse_update_form(form) -> dict:
    """18.2 multipart 入参归一化。"""
    tag_file = form.get("tag_file")
    tag_blob = (
        (_read_upload(tag_file), tag_file.filename, tag_file.content_type)
        if _is_upload(tag_file) else None
    )
    damage_blobs = []
    for f in form.getlist("damage_files"):
        if _is_upload(f):
            damage_blobs.append((_read_upload(f), f.filename, f.content_type))

    return {
        "content_kind": "multipart",
        "operator_name": form.get("operator_name"),
        "asset_no": form.get("asset_no"),
        "asset_type": form.get("asset_type"),
        "asset_name": form.get("asset_name"),
        "brand": form.get("brand"),
        "sku": form.get("sku"),
        "is_damaged": _to_int(form.get("is_damaged")),
        "damage_desc": form.get("damage_desc"),
        "keep_damage_urls": _parse_keep_urls(form),
        "tag_file": tag_blob,
        "damage_files": damage_blobs,
    }


@router.put("/{record_id}")
async def admin_update_record(record_id: int, request: Request, db=Depends(get_db)):
    """18.2 后台编辑补全（JSON 纯文本 / multipart 含照片）。"""
    content_type = (request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        # 纯文本表单字段可能被客户端发成 urlencoded；request.form() 两种都能解析
        form = await request.form()
        payload = _parse_update_form(form)
    elif "application/json" in content_type:
        body = AdminUpdateRequest.model_validate(await request.json())
        payload = body.model_dump()
        payload["content_kind"] = "json"
        payload["keep_damage_urls"] = None
        payload["tag_file"] = None
        payload["damage_files"] = []
    else:
        raise BusinessError(
            4000, "Content-Type 必须为 application/json 或 multipart/form-data"
        )
    data = await run_in_threadpool(
        record_service.admin_update, db, record_id, payload
    )
    return envelope(data=data)


@router.put("/{record_id}/dup-handle")
def admin_dup_handle_record(record_id: int, body: DupHandleRequest, db=Depends(get_db)):
    """18.3 重复编码处理（仅 duplicate_code；closed 批次允许；不改 status/不合并/不建工单）。"""
    data = record_service.dup_handle(db, record_id, body.model_dump())
    return envelope(data=data)
