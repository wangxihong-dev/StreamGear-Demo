# -*- coding: utf-8 -*-
"""导出：盘点表、重复编码、损坏清单；独立无码导出已下线。"""
from __future__ import annotations

from typing import List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.core.deps import get_db, require_admin
from app.core.response import param_error
from app.services import export_service

router = APIRouter(
    prefix="/admin/exports",
    tags=["后台-导出"],
    dependencies=[Depends(require_admin)],
)


def _parse_room_ids(raw: Optional[str]) -> Optional[List[int]]:
    if not raw:
        return None
    try:
        return [int(x.strip()) for x in raw.split(",") if x.strip()]
    except ValueError:
        raise param_error("room_ids 必须为逗号分隔的数字")


def _file_response(content: bytes, filename: str, content_type: str) -> Response:
    ascii_name = filename.encode("ascii", "ignore").decode("ascii") or "download"
    headers = {"Content-Disposition": (
        f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"
    )}
    return Response(content=content, media_type=content_type, headers=headers)


@router.get("/stocktake")
def export_stocktake(
    batch_id: int = Query(...),
    room_ids: Optional[str] = Query(default=None),
    room_type: Optional[str] = Query(default=None),
    floor: Optional[int] = Query(default=None),
    db=Depends(get_db),
):
    ids = _parse_room_ids(room_ids)
    content, filename, media = export_service.export_stocktake(
        db, batch_id, ids, room_type, floor,
    )
    return _file_response(content, filename, media)


@router.get("/duplicate")
def export_duplicate(batch_id: int = Query(...), db=Depends(get_db)):
    content, filename, media = export_service.export_duplicate(db, batch_id)
    return _file_response(content, filename, media)


@router.get("/damage")
def export_damage(batch_id: int = Query(...), room_ids: Optional[str] = None,
                  room_type: Optional[str] = None, floor: Optional[int] = None, db=Depends(get_db)):
    content, filename, media = export_service.export_damage(db, batch_id, _parse_room_ids(room_ids), room_type, floor)
    return _file_response(content, filename, media)
