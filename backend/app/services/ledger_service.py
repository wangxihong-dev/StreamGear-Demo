# -*- coding: utf-8 -*-
"""20.1 台账跨批次搜索 / 20.2 设备历史轨迹（F-22，场景 40/AT-110~AT-112）。

有码设备跨全部有效批次按归一化编号分组取最新一条（可追踪）；无码仅当前批次、
每条独立成行（不可追踪）。软删记录、软删批次一律排除；房间名优先 room_name_snapshot。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.core.response import fmt_date, fmt_datetime, param_error
from app.repositories import batch_repo, record_repo, room_repo
from app.schemas.ledger import NO_CODE_HISTORY_MESSAGE
from app.services import batch_service
from app.services.dedup_service import normalize_asset_no


def _room_name(db: Session, rec) -> Optional[str]:
    """房间名优先提交快照，未提交记录实时取 room.room_name。"""
    if rec.room_name_snapshot:
        return rec.room_name_snapshot
    room = room_repo.get_by_id(db, rec.room_id)
    return room.room_name if room else None


def _batch_map(db: Session, batch_ids) -> dict:
    out = {}
    for bid in set(batch_ids):
        b = batch_repo.get_by_id(db, bid)
        if b is not None:
            out[bid] = b
    return out


def _sort_key(rec, batch) -> tuple:
    """按 shot_at 优先、批次日期次之（取最新）。"""
    return (
        rec.shot_at or datetime.min,
        batch.batch_date if batch else date.min,
    )


def _search_row(rec, room_name, batch, trackable: bool) -> dict:
    return {
        "asset_no": rec.asset_no if trackable else None,
        "trackable": trackable,
        "record_id": rec.record_id,
        "asset_type": rec.asset_type,
        "asset_name": rec.asset_name,
        "brand": rec.brand,
        "sku": rec.sku,
        "status": rec.status,
        "is_damaged": rec.is_damaged,
        "room_id": rec.room_id,
        "room_name": room_name,
        "batch_id": rec.batch_id,
        "batch_name": batch.batch_name if batch else None,
        "batch_date": fmt_date(batch.batch_date) if batch else None,
        "photographer_name": rec.photographer_name,
        "shot_at": fmt_datetime(rec.shot_at),
    }


def search(
    db: Session,
    keyword: Optional[str],
    batch_id: Optional[int],
    page: int,
    page_size: int,
) -> dict:
    kw = (keyword or "").strip()
    if not kw:
        raise param_error("请输入编号或名称关键字")  # 4000

    # 有码：跨全部有效批次，按归一化编号分组取最新
    coded = record_repo.ledger_coded_candidates(db, kw)
    bmap = _batch_map(db, [r.batch_id for r in coded])
    groups: dict[str, object] = {}
    for rec in coded:
        key = normalize_asset_no(rec.asset_no)
        cur = groups.get(key)
        if cur is None or _sort_key(rec, bmap.get(rec.batch_id)) > _sort_key(
            cur, bmap.get(cur.batch_id)
        ):
            groups[key] = rec
    coded_latest = sorted(
        groups.values(),
        key=lambda r: _sort_key(r, bmap.get(r.batch_id)),
        reverse=True,
    )

    # 无码：仅在指定批次内（缺省当天 full_zone；无则不返回无码）
    if batch_id is None:
        nbatch = batch_service.get_current(db, "full_zone")
        nbatch_id = nbatch.batch_id if nbatch else None
    else:
        nbatch = batch_service.require_batch(db, batch_id)  # 显式不存在/软删 → 4040
        nbatch_id = nbatch.batch_id

    if nbatch_id:
        nocode = record_repo.ledger_nocode_candidates(db, nbatch_id, kw)
        nocode = sorted(nocode, key=lambda r: (r.shot_at or datetime.min), reverse=True)
    else:
        nocode = []

    all_rows = coded_latest + nocode
    total = len(all_rows)
    paged = all_rows[(page - 1) * page_size: page * page_size]

    # 补充批次/房间名（含无码批次）
    extra_bmap = _batch_map(db, [r.batch_id for r in nocode])
    bmap.update(extra_bmap)

    items = []
    for rec in paged:
        is_coded = rec in coded_latest
        items.append(_search_row(
            rec, _room_name(db, rec), bmap.get(rec.batch_id), is_coded
        ))

    return {"page": page, "page_size": page_size, "total": total, "items": items}


def history(db: Session, asset_no: Optional[str]) -> dict:
    no = (asset_no or "").strip()
    if not no:
        raise param_error(NO_CODE_HISTORY_MESSAGE)  # AT-112

    norm = normalize_asset_no(no)
    rows = [
        r for r in record_repo.ledger_history_rows(db, norm)
        if normalize_asset_no(r.asset_no) == norm
    ]
    bmap = _batch_map(db, [r.batch_id for r in rows])

    items = []
    for rec in rows:
        batch = bmap.get(rec.batch_id)
        items.append({
            "record_id": rec.record_id,
            "batch_id": rec.batch_id,
            "batch_name": batch.batch_name if batch else None,
            "batch_date": fmt_date(batch.batch_date) if batch else None,
            "batch_type": batch.batch_type if batch else None,
            "room_id": rec.room_id,
            "room_name": _room_name(db, rec),
            "status": rec.status,
            "is_damaged": rec.is_damaged,
            "photographer_name": rec.photographer_name,
            "photographer_role": rec.photographer_role,
            "shot_at": fmt_datetime(rec.shot_at),
            "submitted_at": fmt_datetime(rec.submitted_at),
        })

    return {"asset_no": norm, "total": len(items), "items": items}
