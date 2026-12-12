# -*- coding: utf-8 -*-
"""IntegrityError 唯一约束名 -> 业务码 4090/4091/4092 映射（异常处理器兜底）。"""
import datetime

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exception_handlers import _INTEGRITY_CODE_MAP
from app.db.models.room import Room
from app.db.models.room_claim import RoomClaim
from app.db.models.stocktake import Stocktake
from app.services import batch_service
from tests.conftest import seed_rooms

pytestmark = pytest.mark.usefixtures("db")


def _map_code(exc: IntegrityError):
    text = str(exc.orig) if exc.orig is not None else str(exc)
    for name, (code, _msg) in _INTEGRITY_CODE_MAP.items():
        if name in text:
            return code
    return None


def test_mapping_table_completeness():
    assert set(_INTEGRITY_CODE_MAP) == {"uk_record_dedup", "uk_claim_active", "uk_room_name"}
    assert _INTEGRITY_CODE_MAP["uk_record_dedup"][0] == 4090
    assert _INTEGRITY_CODE_MAP["uk_claim_active"][0] == 4091
    assert _INTEGRITY_CODE_MAP["uk_room_name"][0] == 4092


def test_uk_room_name_violation_maps_4092(db):
    # 种子房间 7101 已占用 room_name='7101'，直接插入同名房间应命中 uk_room_name
    dup = Room(room_name="7101", room_no="T9901", room_type="storage",
               floor=99, enabled=1)
    db.add(dup)
    with pytest.raises(IntegrityError) as ei:
        db.flush()
    db.rollback()
    assert _map_code(ei.value) == 4092


def test_uk_claim_active_violation_maps_4091(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    rid = rooms["7101"]
    db.add(RoomClaim(batch_id=batch.batch_id, room_id=rid,
                     claim_type="zone", claimer_name="张三", status="active"))
    db.commit()
    # 绕过服务层直接插第二条 active：应命中 uk_claim_active 生成列唯一索引
    db.add(RoomClaim(batch_id=batch.batch_id, room_id=rid,
                     claim_type="zone", claimer_name="李四", status="active"))
    with pytest.raises(IntegrityError) as ei:
        db.flush()
    db.rollback()
    assert _map_code(ei.value) == 4091
