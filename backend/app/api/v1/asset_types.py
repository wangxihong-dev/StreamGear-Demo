# -*- coding: utf-8 -*-
"""资产类型字典（api-contract 11.1~11.5）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_db, require_admin
from app.core.response import envelope
from app.schemas.dict import DictCreateBody, DictMergeBody
from app.services import dict_service

router = APIRouter(tags=["资产类型字典"])


@router.get("/asset-types")
def search_types(
    keyword: str = Query(default=""),
    enabled_only: int = Query(default=1),
    db=Depends(get_db),
):
    """11.1 类型搜索（H5 下拉只取 enabled）。"""
    data = dict_service.search(db, keyword or None, bool(enabled_only))
    return envelope(data=data)


@router.post("/asset-types")
def create_type(body: DictCreateBody, db=Depends(get_db)):
    """11.2 手填新增（同名启用幂等返回）。"""
    data = dict_service.create_type(db, body)
    return envelope(data=data)


@router.get("/asset-names")
def autocomplete_names(
    asset_type: str = Query(default=""),
    keyword: str = Query(default=""),
    limit: int = Query(default=10, ge=1, le=50),
    db=Depends(get_db),
):
    """11.5 历史资产名称自动补全。"""
    data = dict_service.autocomplete_names(
        db, asset_type or None, keyword or None, limit
    )
    return envelope(data=data)


@router.post("/admin/asset-types/{dict_id}/disable", dependencies=[Depends(require_admin)])
def disable_type(dict_id: int, db=Depends(get_db)):
    """11.3 停用类型（admin）。"""
    data = dict_service.disable(db, dict_id)
    return envelope(data=data)


@router.post("/admin/asset-types/merge", dependencies=[Depends(require_admin)])
def merge_types(body: DictMergeBody, db=Depends(get_db)):
    """11.4 合并类型（admin，不回写历史字符串）。"""
    data = dict_service.merge(db, body)
    return envelope(data=data)
