# -*- coding: utf-8 -*-
"""资产类型字典业务（api-contract 11.1~11.5）。"""
from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.response import not_found, param_error
from app.db.models.asset_type_dict import AssetTypeDict
from app.repositories import dict_repo, record_repo


def _dict_to_dict(item: AssetTypeDict) -> dict:
    return {
        "dict_id": item.dict_id,
        "type_name": item.type_name,
        "source": item.source,
        "enabled": item.enabled,
        "merged_to_dict_id": item.merged_to_dict_id,
    }


def search(db: Session, keyword: str | None, enabled_only: bool) -> dict:
    """11.1 类型搜索。"""
    items = dict_repo.search(db, keyword or None, enabled_only)
    return {"items": [_dict_to_dict(i) for i in items]}


def get_or_create_type(db: Session, type_name: str, created_by_name: str) -> AssetTypeDict:
    """无码登记自动沉淀 / 手填新增的统一逻辑（11.2）。

    - 同名启用：幂等返回既有项；
    - 同名停用/被合并：抛 4000 提示；
    - 无同名：新建 user 项。
    调用方负责 commit（可并入调用方事务）。
    """
    name = type_name.strip()
    existing = dict_repo.get_by_name(db, name)
    if existing is not None:
        if existing.enabled == 1:
            return existing
        raise param_error("该类型已停用，请联系管理员")
    item = AssetTypeDict(
        type_name=name,
        source="user",
        created_by_name=created_by_name,
        enabled=1,
    )
    dict_repo.add(db, item)
    try:
        db.flush()
    except IntegrityError:
        # 并发同名插入：回滚保存点/取既有项
        db.rollback()
        existing = dict_repo.get_by_name(db, name)
        if existing is not None and existing.enabled == 1:
            return existing
        raise
    return item


def create_type(db: Session, body) -> dict:
    """11.2 手填新增（独立接口，自行提交）。"""
    item = get_or_create_type(db, body.type_name, body.created_by_name)
    db.commit()
    db.refresh(item)
    return _dict_to_dict(item)


def disable(db: Session, dict_id: int) -> dict:
    """11.3 停用（历史记录字符串不回写）。"""
    item = dict_repo.get_by_id(db, dict_id)
    if item is None:
        raise not_found("资产类型不存在")
    item.enabled = 0
    db.commit()
    db.refresh(item)
    return _dict_to_dict(item)


def merge(db: Session, body) -> dict:
    """11.4 合并：source 项 enabled=0 + merged_to_dict_id=target。"""
    target = dict_repo.get_by_id(db, body.target_id)
    if target is None:
        raise not_found("目标类型不存在")
    if body.target_id in body.source_ids:
        raise param_error("目标类型不能同时是被合并项")
    sources = [dict_repo.get_by_id(db, sid) for sid in body.source_ids]
    if any(s is None for s in sources):
        raise not_found("被合并类型不存在")
    for item in sources:
        item.enabled = 0
        item.merged_to_dict_id = body.target_id
    db.commit()
    return {
        "source_ids": body.source_ids,
        "target_id": body.target_id,
        "merged_count": len(body.source_ids),
    }


def autocomplete_names(
    db: Session, asset_type: str | None, keyword: str | None, limit: int
) -> dict:
    """11.5 历史 asset_name 去重提示。"""
    names = record_repo.distinct_asset_names(
        db, asset_type or None, keyword or None, max(1, min(limit, 50))
    )
    return {"items": names}
