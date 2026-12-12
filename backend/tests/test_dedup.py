# -*- coding: utf-8 -*-
"""三级查重顺序、软删除后可重拍、无码不冲突（architecture 6）。"""
import datetime

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.models.device_record import DeviceRecord
from app.db.models.room import Room
from app.db.models.stocktake import Stocktake
from app.services import dedup_service, batch_service
from tests.conftest import make_record, seed_rooms

pytestmark = pytest.mark.usefixtures("db")


def _raw_record(batch, room, asset_no, *, status="normal", code_type="manual"):
    """绕过应用层查重，直接构造一行（用于验证数据库层唯一索引兜底）。"""
    return DeviceRecord(
        batch_id=batch.batch_id,
        batch_type=batch.batch_type,
        room_id=room.room_id,
        room_no=room.room_no,
        room_type=room.room_type,
        floor=room.floor,
        claim_type="zone",
        photographer_role="tech",
        photographer_name="测试",
        asset_no=asset_no,
        asset_type="采集卡",
        asset_name="采集卡",
        code_type=code_type,
        confidence="manual",
        status=status,
        is_deleted=0,
        need_recheck=0,
        tag_photo_path="",
        ocr_raw_text=None,
        retry_count=0,
        shot_at=datetime.datetime.now(),
    )


def _yesterday_batch(db):
    """直接构造昨天的集中批次（用于跨批次查重）。"""
    day = datetime.date.today() - datetime.timedelta(days=1)
    b = Stocktake(
        batch_type="full_zone",
        batch_date=day,
        batch_name=f"{day.strftime('%Y%m%d')}集中盘点",
        status="closed",
        created_by_name="测试",
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    return b


def test_no_duplicate(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    room = db.get(Room, rooms["7101"])
    make_record(db, batch, room, asset_no="2091000001")
    r = dedup_service.check(db, batch.batch_id, room.room_id, "2091099999")
    assert r.level is None


def test_same_room_first_priority(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    room = db.get(Room, rooms["7101"])
    make_record(db, batch, room, asset_no="2091000001")
    # 同时在另一房间造同编号：同房间优先级应高于跨房间
    room2 = db.get(Room, rooms["7102"])
    make_record(db, batch, room2, asset_no="2091000001")
    r = dedup_service.check(db, batch.batch_id, room.room_id, "2091000001")
    assert r.level == "same_room"
    assert r.ref.room_id == room.room_id


def test_cross_room(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    room1 = db.get(Room, rooms["7101"])
    room2 = db.get(Room, rooms["7102"])
    first = make_record(db, batch, room1, asset_no="2091000002")
    r = dedup_service.check(db, batch.batch_id, room2.room_id, "2091000002")
    assert r.level == "cross_room"
    assert r.ref.record_id == first.record_id  # 指向最早一条
    assert r.ref_room.room_name == "7101"


def test_cross_batch_warning(db):
    rooms = seed_rooms(db)
    room = db.get(Room, rooms["7101"])
    old = _yesterday_batch(db)
    make_record(db, old, room, asset_no="2091000003")
    today = batch_service.create_full_zone_today(db, "刘队长")
    r = dedup_service.check(db, today.batch_id, room.room_id, "2091000003")
    assert r.level == "cross_batch"
    assert r.ref_batch.batch_id == old.batch_id


def test_soft_deleted_can_reshoot(db):
    """软删除后同编号可重新入账（查重只看有效记录）。"""
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    room = db.get(Room, rooms["7101"])
    rec = make_record(db, batch, room, asset_no="2091000004")
    rec.is_deleted = 1
    rec.deleted_by_name = "张三"
    rec.deleted_at = datetime.datetime.now()
    db.commit()
    r = dedup_service.check(db, batch.batch_id, room.room_id, "2091000004")
    assert r.level is None


def test_no_code_never_conflicts(db):
    """无码（asset_no 为空）不参与查重。"""
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    room = db.get(Room, rooms["7101"])
    make_record(db, batch, room, asset_no=None, status="no_code")
    r = dedup_service.check(db, batch.batch_id, room.room_id, "")
    assert r.level is None
    r2 = dedup_service.check(db, batch.batch_id, room.room_id, "   ")
    assert r2.level is None


def test_exclude_record_id_for_edit(db):
    """编辑改编号排除自身。"""
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    room = db.get(Room, rooms["7101"])
    rec = make_record(db, batch, room, asset_no="2091000005")
    r = dedup_service.check(
        db, batch.batch_id, room.room_id, "2091000005", exclude_record_id=rec.record_id)
    assert r.level is None


def test_duplicate_info_and_existing_brief(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    room1 = db.get(Room, rooms["7101"])
    room2 = db.get(Room, rooms["7102"])
    first = make_record(db, batch, room1, name="张三", asset_no="2091000006")
    r = dedup_service.check(db, batch.batch_id, room2.room_id, "2091000006")
    info = dedup_service.duplicate_info(r)
    assert info["level"] == "cross_room"
    assert info["ref_record_id"] == first.record_id
    assert info["ref_room_name"] == "7101"
    assert info["ref_photographer_name"] == "张三"
    brief = dedup_service.existing_brief(r)
    assert brief["record_id"] == first.record_id
    assert "shot_at" in brief


# ---------------- 数据库层 uk_record_dedup 兜底（CONTRACT-ISSUES #1 回归） ----------------
def test_db_unique_blocks_two_active_records(db):
    """有效记录 deleted_at=NULL：旧唯一索引 (...,deleted_at) 因 MySQL 视 NULL 互不相等而失效；
    改用 dedup_key 生成列后，同批次同房间同编号的两条有效记录必须被数据库拦截。"""
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    room = db.get(Room, rooms["7101"])
    db.add(_raw_record(batch, room, "2091000010"))
    db.commit()
    db.add(_raw_record(batch, room, "2091000010"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_db_unique_allows_reshoot_after_soft_delete(db):
    """软删除后 dedup_key 变为删除时刻（微秒），同编号可重新入账，不撞唯一索引。"""
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    room = db.get(Room, rooms["7101"])
    first = _raw_record(batch, room, "2091000011")
    db.add(first)
    db.commit()
    first.is_deleted = 1
    first.deleted_by_name = "测试"
    first.deleted_at = datetime.datetime.now()
    db.commit()
    # 同编号新记录（有效）应可插入
    db.add(_raw_record(batch, room, "2091000011"))
    db.commit()


def test_db_unique_allows_multiple_no_code(db):
    """无码记录 asset_no=NULL，唯一索引中 NULL 互不相等，同房间可有多条无码记录。"""
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    room = db.get(Room, rooms["7101"])
    db.add(_raw_record(batch, room, None, status="no_code", code_type="none"))
    db.add(_raw_record(batch, room, None, status="no_code", code_type="none"))
    db.commit()  # 不应抛 IntegrityError
    assert db.query(DeviceRecord).filter(
        DeviceRecord.batch_id == batch.batch_id,
        DeviceRecord.room_id == room.room_id,
        DeviceRecord.status == "no_code",
    ).count() == 2
