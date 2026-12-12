# -*- coding: utf-8 -*-
"""
群消息文案纯函数（architecture 8.1，冻结 5 种模板）。

build_messages(records, room, role) 不联网、不读请求、不查库，
输入本房间有效记录与房间信息，输出文案与统计；单测重点模块。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.response import param_error
from app.repositories import claim_repo
from app.services import batch_service, dashboard_service

# 中文数字（数量聚合文案，2 用"两"，如"两个灯罩损坏"）
_CN_NUM = {
    1: "一",
    2: "两",
    3: "三",
    4: "四",
    5: "五",
    6: "六",
    7: "七",
    8: "八",
    9: "九",
    10: "十",
}


def cn_number(n: int) -> str:
    """1→一、2→两、3~10 中文数字，超过 10 用阿拉伯数字。"""
    if n in _CN_NUM:
        return _CN_NUM[n]
    return str(n)


@dataclass
class MessageStats:
    total: int = 0
    damaged: int = 0
    no_code: int = 0
    duplicate: int = 0


def _name_for_no_code(rec) -> str:
    """无码明细名称：优先 asset_name，为空取 asset_type。"""
    name = (rec.asset_name or "").strip()
    if name:
        return name
    return (rec.asset_type or "设备").strip() or "设备"


def _damage_type(rec) -> str:
    """损坏聚合的类型名：asset_type 为空时取 asset_name，再兜底"设备"。"""
    t = (rec.asset_type or "").strip()
    if t:
        return t
    name = (rec.asset_name or "").strip()
    return name if name else "设备"


def _damage_clauses(records) -> List[str]:
    """同类型聚合：1 → 一损坏{类型}；≥2 → {中文数量}个{类型}损坏。"""
    groups: dict[str, int] = {}
    for r in records:
        groups[_damage_type(r)] = groups.get(_damage_type(r), 0) + 1
    clauses: List[str] = []
    for type_name, cnt in groups.items():
        if cnt == 1:
            clauses.append(f"一损坏{type_name}")
        else:
            clauses.append(f"{cn_number(cnt)}个{type_name}损坏")
    return clauses


def _tech_detail(records) -> str:
    """技术人员异常明细，顺序：无码 → 损坏 → 重复编码；无异常固定文案。"""
    clauses: List[str] = []
    for r in records:
        if r.status == "no_code":
            clauses.append(f"{_name_for_no_code(r)}无码")
    clauses.extend(_damage_clauses([r for r in records if r.is_damaged == 1]))
    for r in records:
        if r.status == "duplicate_code" and r.asset_no:
            ref_room = r.duplicate_ref_room or "其他房间"
            clauses.append(f"编号{r.asset_no}与{ref_room}重复")
    return " / ".join(clauses) if clauses else "无异常"


def stats_of(records) -> MessageStats:
    """Q-30 统计口径：含无码、损坏、重复码、待补录。"""
    return MessageStats(
        total=len(records),
        damaged=sum(1 for r in records if r.is_damaged == 1),
        no_code=sum(1 for r in records if r.status == "no_code"),
        duplicate=sum(1 for r in records if r.status == "duplicate_code"),
    )


def build_message(records, room, role: str) -> dict:
    """单房间文案（records 为本房间本批次有效记录；room 为房间对象/字典）。

    返回 {room_id, room_name, room_type, text, stats}（api-contract 9.2）。
    """
    room_name = room.room_name if not isinstance(room, dict) else room["room_name"]
    room_type = room.room_type if not isinstance(room, dict) else room["room_type"]
    room_id = room.room_id if not isinstance(room, dict) else room["room_id"]
    is_live = room_type == "live_room"
    stats = stats_of(records)

    if role == "store_manager":
        # 店长模板：直播间 / 库房其他，两种
        if is_live:
            text = (
                f"{room_name} 直播间设备自查：共 {stats.total} 台 / "
                f"损坏 {stats.damaged} / 无码 {stats.no_code}"
            )
        else:
            text = (
                f"{room_name} 设备自查：共 {stats.total} 台 / "
                f"损坏 {stats.damaged} / 无码 {stats.no_code}"
            )
    else:
        # 技术模板：直播间 3 类 / 库房其他共用 2 类
        suffix = "直播间设备" if is_live else "设备"
        text = f"{room_name} {suffix} / {_tech_detail(records)}"

    return {
        "room_id": room_id,
        "room_name": room_name,
        "room_type": room_type,
        "text": text,
        "stats": {
            "total": stats.total,
            "damaged": stats.damaged,
            "no_code": stats.no_code,
            "duplicate": stats.duplicate,
        },
    }


def build_messages(records_by_room: dict, rooms: dict, role: str) -> List[dict]:
    """批量生成（9.2 预览用）。records_by_room/rooms: room_id -> 记录列表/房间。"""
    items: List[dict] = []
    for room_id, records in records_by_room.items():
        room = rooms[room_id]
        items.append(build_message(records, room, role))
    return items


# ---------------- 21.1 未提交催办文案（F-24，纯函数不发送） ----------------
def _reminder_text(row: dict) -> str:
    """已认领/未认领两类默认模板。"""
    room_name = row["room_name"]
    claimer = row.get("claimer_name")
    if row["room_state"] == "claimed" and claimer:
        return f"{claimer}，你好，请尽快完成 {room_name} 房间的设备清点并提交。"
    return f"{room_name} 房间尚未认领，请尽快安排认领并完成设备清点与提交。"


def build_reminder(
    db: Session,
    batch_id: int,
    room_ids: Optional[list],
    claimer_names: Optional[list],
) -> dict:
    """生成未提交催办文案（不调用飞书、不发送、无网络副作用）。

    room_ids ∪ claimer_names 展开为 active 认领房间去重；只对 unclaimed/claimed
    生成文案，已提交进 skipped_rooms（recheck 未提交项由待办工作台处理）。
    """
    batch = batch_service.require_batch(db, batch_id)  # 不存在/软删 → 4040；closed 允许

    room_ids = list(room_ids or [])
    claimer_names = list(claimer_names or [])
    if not room_ids and not claimer_names:
        raise param_error("room_ids 与 claimer_names 至少传一个")  # 4000

    # 两个来源去重合并；claimer_names 展开为其名下 active 认领的全部房间
    target = set(int(rid) for rid in room_ids)
    for name in claimer_names:
        n = (name or "").strip()
        if not n:
            continue
        for c in claim_repo.list_active_by_claimer(db, batch.batch_id, n):
            target.add(c.room_id)

    # 看板房间行（已按 floor/room_no 排序，full_zone 与 daily 口径一致）
    rows = dashboard_service.batch_room_rows(db, batch)

    items: List[dict] = []
    skipped: List[dict] = []
    for row in rows:
        if row["room_id"] not in target:
            continue
        state = row["room_state"]
        if state in ("unclaimed", "claimed"):
            items.append({
                "room_id": row["room_id"],
                "room_name": row["room_name"],
                "room_state": state,
                "claimer_name": row.get("claimer_name") if state == "claimed" else None,
                "text": _reminder_text(row),
            })
        else:
            # 已提交（submitted/submitted_recheck）跳过
            skipped.append({
                "room_id": row["room_id"],
                "room_name": row["room_name"],
                "reason": "already_submitted",
            })

    # 目标中存在但看板无行（无数据且未启用房间）无可催办内容，直接忽略
    merged_parts = [
        f"{it['room_name']}（{it['claimer_name'] or '未认领'}）" for it in items
    ]
    merged_text = (
        "请尽快完成以下房间的设备清点并提交：" + "、".join(merged_parts) + "。"
        if merged_parts else ""
    )

    return {
        "batch_id": batch.batch_id,
        "items": items,
        "merged_text": merged_text,
        "skipped_rooms": skipped,
    }
