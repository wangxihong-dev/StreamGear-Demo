# -*- coding: utf-8 -*-
"""资产类型字典数据访问。"""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.asset_type_dict import AssetTypeDict


def get_by_id(db: Session, dict_id: int) -> Optional[AssetTypeDict]:
    return db.get(AssetTypeDict, dict_id)


def get_by_name(db: Session, type_name: str) -> Optional[AssetTypeDict]:
    return db.execute(
        select(AssetTypeDict).where(AssetTypeDict.type_name == type_name)
    ).scalar_one_or_none()


def search(
    db: Session, keyword: Optional[str], enabled_only: bool, limit: int = 100
) -> List[AssetTypeDict]:
    stmt = select(AssetTypeDict)
    if enabled_only:
        stmt = stmt.where(AssetTypeDict.enabled == 1)
    if keyword:
        stmt = stmt.where(AssetTypeDict.type_name.like(f"%{keyword}%"))
    stmt = stmt.order_by(AssetTypeDict.dict_id.asc()).limit(limit)
    return list(db.execute(stmt).scalars().all())


def add(db: Session, item: AssetTypeDict) -> AssetTypeDict:
    db.add(item)
    db.flush()
    return item
