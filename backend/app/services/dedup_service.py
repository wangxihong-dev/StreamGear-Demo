# -*- coding: utf-8 -*-
"""
编号规范化与三级查重（architecture 6，api-contract 3.5/8.1/14.2）。

绿分支自动入账、黄确认、手动建记录、编辑改编号四处共用本模块；
无码（asset_no 为空）不参与查重；软删除后同编号可重新入账。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sqlalchemy.orm import Session

from app.db.models.device_record import DeviceRecord
from app.db.models.room import Room
from app.db.models.stocktake import Stocktake
from app.repositories import batch_repo, record_repo, room_repo
from app.services.serializers import photo_url


def normalize_asset_no(raw: Optional[str]) -> str:
    """入库前规范化：去首尾半角/全角空格；不转大小写、不改前导零、不做字符替换。"""
    if raw is None:
        return ""
    return raw.strip().strip("\u3000").strip()


@dataclass
class DedupResult:
    """查重结果。level=None 表示无冲突；ref 为对方（最早）记录。"""

    level: Optional[str]  # same_room / cross_room / cross_batch / None
    ref: Optional[DeviceRecord] = None
    ref_room: Optional[Room] = None
    ref_batch: Optional[Stocktake] = None

    @property
    def has_duplicate(self) -> bool:
        return self.level is not None


def check(
    db: Session,
    batch_id: int,
    room_id: int,
    asset_no: str,
    exclude_record_id: Optional[int] = None,
) -> DedupResult:
    """按 architecture 6.2 顺序执行三级查重。

    ``exclude_record_id``：编辑记录改编号时排除自身。
    """
    no = normalize_asset_no(asset_no)
    if not no:
        return DedupResult(level=None)

    same = record_repo.find_same_room(db, batch_id, room_id, no)
    if same and same.record_id != exclude_record_id:
        return DedupResult(
            level="same_room",
            ref=same,
            ref_room=room_repo.get_by_id(db, same.room_id),
            ref_batch=batch_repo.get_by_id(db, same.batch_id),
        )
    cross = record_repo.find_cross_room(db, batch_id, room_id, no)
    if cross and cross.record_id != exclude_record_id:
        return DedupResult(
            level="cross_room",
            ref=cross,
            ref_room=room_repo.get_by_id(db, cross.room_id),
            ref_batch=batch_repo.get_by_id(db, cross.batch_id),
        )
    other = record_repo.find_cross_batch(db, batch_id, no)
    if other and other.record_id != exclude_record_id:
        return DedupResult(
            level="cross_batch",
            ref=other,
            ref_room=room_repo.get_by_id(db, other.room_id),
            ref_batch=batch_repo.get_by_id(db, other.batch_id),
        )
    return DedupResult(level=None)


def _ref_room_name(result: DedupResult) -> Optional[str]:
    if result.ref_room is not None:
        return result.ref_room.room_name
    return result.ref.room_name_snapshot if result.ref else None


def duplicate_info(result: DedupResult) -> dict:
    """DuplicateInfo（api-contract 3.5）。"""
    ref = result.ref
    if ref is None:
        return {}
    ref_room_name = _ref_room_name(result)
    batch_date = result.ref_batch.batch_date if result.ref_batch else None
    from app.core.response import fmt_date, fmt_datetime

    return {
        "level": result.level,
        "ref_record_id": ref.record_id,
        "ref_room_id": ref.room_id,
        "ref_room_name": ref_room_name,
        "ref_batch_id": ref.batch_id,
        "ref_batch_date": fmt_date(batch_date),
        "ref_photographer_name": ref.photographer_name,
        "ref_shot_at": fmt_datetime(ref.shot_at),
        "ref_thumb_url": photo_url(ref.tag_thumb_path),
    }


def existing_brief(result: DedupResult) -> dict:
    """4090 响应体中的 existing（api-contract 8.1 ④）。"""
    ref = result.ref
    if ref is None:
        return {}
    from app.core.response import fmt_datetime

    return {
        "record_id": ref.record_id,
        "asset_no": ref.asset_no,
        "tag_thumb_url": photo_url(ref.tag_thumb_path),
        "photographer_name": ref.photographer_name,
        "shot_at": fmt_datetime(ref.shot_at),
        "status": ref.status,
    }
