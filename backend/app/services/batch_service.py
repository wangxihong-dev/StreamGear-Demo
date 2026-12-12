# -*- coding: utf-8 -*-
"""批次业务（api-contract 4.1~4.4、architecture 9）。

- full_zone：当天一键创建，幂等靠 uk_stocktake_date_type；
- daily：当天第一条店长记录写入时懒创建；
- 只由队长手动结束；closed 后写操作一律 4230。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.response import (
    BusinessError,
    CODE_NOT_FOUND,
    batch_already_exists,
    batch_closed,
    batch_not_empty,
    not_found,
    param_error,
)
from app.db.models.stocktake import Stocktake
from app.repositories import batch_repo, claim_repo, host_photo_repo, record_repo
from app.services import serializers, storage_service

DATE_FORMAT = "%Y-%m-%d"

# 批次类型中文名
TYPE_LABELS = {"full_zone": "集中盘点", "daily": "店长自查"}


def today() -> date:
    """服务器当天日期（容器固定 TZ=Asia/Shanghai）。"""
    return datetime.now().date()


def full_zone_name(day: date) -> str:
    return f"{day.strftime(DATE_FORMAT)} 集中盘点"


def daily_name(day: date) -> str:
    return f"{day.strftime(DATE_FORMAT)} 店长自查"


def get_current(
    db: Session, batch_type: str, day: Optional[date] = None
) -> Optional[Stocktake]:
    day = day or today()
    return batch_repo.get_today(db, batch_type, day)


def _insert_effective(
    db: Session,
    batch_type: str,
    day: date,
    batch_name: str,
    created_by_name: Optional[str],
) -> tuple[Stocktake, bool]:
    """内部统一：在已确认无有效批次时插入新批次。

    唯一约束 uk_stocktake_date_type 并发兜底：若并发下已有有效批次，
    回滚后取回并返回 (existing, False)；否则返回 (batch, True)。
    """
    batch = Stocktake(
        batch_type=batch_type,
        batch_name=batch_name,
        batch_date=day,
        created_by_name=created_by_name,
        status="open",
    )
    batch_repo.add(db, batch)
    try:
        db.commit()
    except IntegrityError:
        # 并发下唯一约束兜底：回滚后返回已存在的有效批次
        db.rollback()
        existing = batch_repo.get_active_by_date_type(db, day, batch_type)
        if existing is None:
            raise
        return existing, False
    db.refresh(batch)
    return batch, True


def _get_or_create_effective(
    db: Session,
    batch_type: str,
    day: date,
    batch_name: str,
    created_by_name: Optional[str],
) -> tuple[Stocktake, bool]:
    """统一"同日期同类型有效唯一"：先查 active，无则插入，IntegrityError 兜底。

    一键创建（4.2）与 daily 懒创建走这里：已存在则返回已有批次（对外 200）。
    """
    existing = batch_repo.get_active_by_date_type(db, day, batch_type)
    if existing is not None:
        return existing, False
    return _insert_effective(db, batch_type, day, batch_name, created_by_name)


def create_full_zone_today(db: Session, created_by_name: str) -> Stocktake:
    """幂等创建当天集中盘点批次；并发/重复点击返回已存在批次（200）。"""
    day = today()
    batch, _ = _get_or_create_effective(
        db, "full_zone", day, full_zone_name(day), created_by_name
    )
    return batch


def get_or_create_daily(db: Session, day: Optional[date] = None) -> Stocktake:
    """店长记录写入时懒创建当天 daily 批次（并发安全，已存在返回已有）。"""
    day = day or today()
    batch, _ = _get_or_create_effective(
        db, "daily", day, daily_name(day), None
    )
    return batch


def close_batch(db: Session, batch_id: int, closed_by_name: str) -> Stocktake:
    """结束批次（已结束再调用幂等返回原批次）。"""
    batch = batch_repo.get_by_id(db, batch_id)
    if batch is None:
        raise not_found("批次不存在")
    if batch.status == "closed":
        return batch
    batch.status = "closed"
    batch.closed_by_name = closed_by_name
    batch.closed_at = datetime.now()
    db.commit()
    db.refresh(batch)
    return batch


def list_history(
    db: Session, batch_type: Optional[str], page: int, page_size: int
):
    return batch_repo.list_paginated(
        db, batch_type, (page - 1) * page_size, page_size
    )


def require_batch(db: Session, batch_id: int) -> Stocktake:
    """按 id 取批次，不存在 4040。"""
    batch = batch_repo.get_by_id(db, batch_id)
    if batch is None:
        raise not_found("批次不存在")
    return batch


def require_open(batch: Stocktake) -> None:
    """写操作前置：批次 closed 一律 4230。"""
    if batch.status == "closed":
        raise batch_closed()


def resolve_batch_for_upload(
    db: Session, photographer_role: str, batch_id: Optional[int]
) -> Stocktake:
    """上传/建记录时解析批次：店长懒创建 daily；技术必须传 batch_id。"""
    if photographer_role == "store_manager":
        return get_or_create_daily(db)
    if not batch_id:
        raise BusinessError(4000, "技术人员上传必须带 batch_id")
    batch = require_batch(db, batch_id)
    require_open(batch)
    return batch


# ===================== v0.3 批次管理（4.5~4.9） =====================
def parse_batch_date(raw: str) -> date:
    """解析 YYYY-MM-DD 批次日期；非法返回 4000。"""
    if not raw or not str(raw).strip():
        raise param_error("批次日期不能为空")
    try:
        return datetime.strptime(str(raw).strip(), DATE_FORMAT).date()
    except ValueError:
        raise param_error("批次日期格式应为 YYYY-MM-DD")


def manual_default_name(batch_type: str, day: date) -> str:
    """4.5 自主创建默认名：类型中文名 + 日期，如「集中盘点 2026-10-23」。"""
    label = TYPE_LABELS.get(batch_type, batch_type)
    return f"{label} {day.strftime(DATE_FORMAT)}"


def create_batch_manual(
    db: Session,
    batch_type: str,
    batch_date: str,
    batch_name: Optional[str],
    created_by_name: str = "系统管理员",
) -> Stocktake:
    """4.5 PC 自主创建批次：同日期同类型有效批次已存在 → 4096。"""
    day = parse_batch_date(batch_date)
    existing = batch_repo.get_active_by_date_type(db, day, batch_type)
    if existing is not None:
        # v0.3.1 契约订正：4096 data 为完整 Batch DTO（含 batch_name，与 4.5 成功返回同一序列化函数）
        raise batch_already_exists(
            message="该批次已存在，请返回列表查看",
            data=serializers.batch_to_dict(existing),
        )
    name = (batch_name or "").strip() or manual_default_name(batch_type, day)
    batch, created = _insert_effective(db, batch_type, day, name, created_by_name)
    if not created:
        # 并发兜底：唯一约束命中，已被另一请求创建
        raise batch_already_exists(
            message="该批次已存在，请返回列表查看",
            data=serializers.batch_to_dict(batch),
        )
    return batch


def reopen(db: Session, batch_id: int) -> Stocktake:
    """4.6 重开批次：closed→open，清 closed_at/closed_by_name；open 幂等；软删 4040。"""
    batch = batch_repo.get_by_id(db, batch_id)
    if batch is None:
        raise not_found("批次不存在或已删除")
    if batch.status == "open":
        return batch
    batch.status = "open"
    batch.closed_at = None
    batch.closed_by_name = None
    db.commit()
    db.refresh(batch)
    return batch


def delete_batch(db: Session, batch_id: int, force: int, operator_name: str) -> str:
    """空批次硬删；非空批次须 force=1，并同事务处理设备、认领和主机照片。"""
    batch = batch_repo.get_for_update(db, batch_id, include_deleted=True)
    if batch is None or batch.is_deleted == 1:
        db.rollback()
        raise not_found("批次不存在或已删除")

    counts = batch_repo.count_effective(db, batch_id)
    is_empty = (
        counts["device_count"] == 0 and counts["claim_count"] == 0
        and counts["host_photo_count"] == 0
    )
    if is_empty:
        record_repo.hard_delete_all_by_batch(db, batch_id)
        claim_repo.hard_delete_all_by_batch(db, batch_id)
        batch_repo.hard_delete(db, batch)
        db.commit()
        return "hard"

    if force != 1:
        db.rollback()
        message = (
            f"该批次含 {counts['device_count']} 个有效设备、"
            f"{counts['claim_count']} 个认领、{counts['host_photo_count']} 张主机照片，"
            "无法直接删除"
        )
        raise batch_not_empty(data={**counts, "message": message})

    now = datetime.now()
    record_repo.soft_delete_effective_by_batch(db, batch_id, operator_name, now)
    claim_repo.release_active_by_batch(db, batch_id)
    host_paths = host_photo_repo.delete_by_batch(db, batch_id)
    batch_repo.mark_deleted(db, batch, now)
    db.commit()
    storage_service.delete_files(host_paths)
    return "soft"


def get_detail(db: Session, batch_id: int) -> Stocktake:
    """4.10 批次详情（H5 只读）：软删/不存在 4040。"""
    return require_batch(db, batch_id)
