# -*- coding: utf-8 -*-
"""v0.3 17.1 房间详情、18.1 后台手动新增测试。"""
import datetime
import io

from app.db.models.room import Room
from app.db.models.asset_type_dict import AssetTypeDict
from app.db.session import SessionLocal
from tests.conftest import PREFIX, claim, make_record


def _png_bytes(color=(255, 0, 0)):
    from PIL import Image

    im = Image.new("RGB", (16, 16), color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _mk(db, day, btype="full_zone"):
    from app.services import batch_service
    return batch_service.create_batch_manual(db, btype, day, None, "系统管理员")


def _rooms(db):
    return db.query(Room).order_by(Room.room_id).all()


# ===================== 17.1 房间详情 =====================
def test_detail_room_not_found_4040(admin_client):
    r = admin_client.get(f"{PREFIX}/admin/rooms/9999999/detail")
    assert r.status_code == 404
    assert r.json()["code"] == 4040


def test_detail_no_batch_today_returns_empty(admin_client, db):
    """当天无 full_zone：batch=null、summary 全 0、items 空、state=unclaimed。"""
    room = _rooms(db)[0]
    # 建一个非当天的批次，确保默认（当天 full_zone）仍为空
    _mk(db, "2026-08-01")
    r = admin_client.get(f"{PREFIX}/admin/rooms/{room.room_id}/detail")
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["batch"] is None
    assert d["batch_id"] is None
    assert d["claim"] is None
    assert d["room_state"] == "unclaimed"
    assert d["submitted_at"] is None
    assert d["summary"] == {
        "total_count": 0, "uncertain_count": 0, "no_code_count": 0,
        "damaged_count": 0, "duplicate_count": 0, "recheck_count": 0,
    }
    assert d["total"] == 0 and d["items"] == []


def test_detail_soft_deleted_batch_4040(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-02")
    # 空批次硬删
    from app.services import batch_service
    batch_service.delete_batch(db, batch.batch_id, 1, "系统管理员")
    r = admin_client.get(f"{PREFIX}/admin/rooms/{room.room_id}/detail?batch_id={batch.batch_id}")
    assert r.status_code == 404
    assert r.json()["code"] == 4040


def test_detail_disabled_room_queryable(admin_client, db):
    """停用房间也可查（F-18）。"""
    from app.services import room_service
    room = _rooms(db)[0]
    room_service.set_enabled(db, room.room_id, 0)
    r = admin_client.get(f"{PREFIX}/admin/rooms/{room.room_id}/detail")
    assert r.status_code == 200
    assert r.json()["data"]["room"]["room_id"] == room.room_id
    assert r.json()["data"]["room"]["enabled"] == 0


def test_detail_full_zone_counts_state_claim_order(admin_client, db):
    rooms = _rooms(db)
    room = rooms[0]
    batch = _mk(db, "2026-08-03")
    bid = batch.batch_id
    claim(db, bid, [room.room_id], "张三", "yellow")
    now = datetime.datetime.now()
    r1 = make_record(db, batch, room, name="张三", asset_no="2091000101", status="normal")
    make_record(db, batch, room, name="张三", asset_no="2091000102", status="uncertain",
                code_type="ocr", confidence="medium")
    make_record(db, batch, room, name="张三", asset_no=None, status="no_code",
                code_type="none")
    make_record(db, batch, room, name="张三", asset_no="2091000104", is_damaged=1)
    make_record(db, batch, room, name="张三", asset_no="2091000105", status="duplicate_code")
    r6 = make_record(db, batch, room, name="张三", asset_no="2091000106", status="normal")
    r6.need_recheck = 1
    # 全部提交（submitted_at 非空）
    for rec in [r1, r6]:
        rec.submitted_at = now
    db.commit()

    r = admin_client.get(f"{PREFIX}/admin/rooms/{room.room_id}/detail?batch_id={bid}")
    d = r.json()["data"]
    assert d["batch"]["batch_id"] == bid
    assert d["batch"]["status"] == "open"
    # active 认领子集
    assert d["claim"] is not None
    assert d["claim"]["claim_type"] == "zone"
    assert d["claim"]["claimer_name"] == "张三"
    assert d["claim"]["status"] == "active"
    # 计数（看板同口径）
    assert d["summary"] == {
        "total_count": 6, "uncertain_count": 1, "no_code_count": 1,
        "damaged_count": 1, "duplicate_count": 1, "recheck_count": 1,
    }
    assert d["total"] == 6
    # 有 need_recheck 且已提交 → submitted_recheck
    assert d["room_state"] == "submitted_recheck"
    assert d["submitted_at"] is not None
    # 异常置顶：uncertain/no_code/damaged 在前
    statuses = [it["status"] for it in d["items"]]
    assert statuses[0] == "uncertain"
    assert statuses[1] == "no_code"
    # DeviceRecord DTO 含 dup_handle_*
    assert d["items"][0]["dup_handle_status"] == "pending"


def test_detail_full_zone_submitted_state(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-04")
    claim(db, batch.batch_id, [room.room_id], "张三", "yellow")
    rec = make_record(db, batch, room, name="张三")
    rec.submitted_at = datetime.datetime.now()
    db.commit()
    r = admin_client.get(
        f"{PREFIX}/admin/rooms/{room.room_id}/detail?batch_id={batch.batch_id}"
    )
    assert r.json()["data"]["room_state"] == "submitted"


def test_detail_daily_claim_null_state_from_records(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-05", btype="daily")
    rec = make_record(db, batch, room, name="店长", asset_no="2091000201")
    rec.submitted_at = datetime.datetime.now()
    db.commit()
    r = admin_client.get(
        f"{PREFIX}/admin/rooms/{room.room_id}/detail?batch_id={batch.batch_id}"
    )
    d = r.json()["data"]
    assert d["claim"] is None
    assert d["room_state"] == "submitted"  # daily 有记录且已提交
    assert d["summary"]["total_count"] == 1


def test_detail_pagination(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-06")
    claim(db, batch.batch_id, [room.room_id], "张三", "yellow")
    for i in range(25):
        make_record(db, batch, room, name="张三", asset_no=f"2091000{300+i}")
    r1 = admin_client.get(
        f"{PREFIX}/admin/rooms/{room.room_id}/detail?batch_id={batch.batch_id}&page=1&page_size=20"
    ).json()["data"]
    assert r1["total"] == 25 and len(r1["items"]) == 20 and r1["page"] == 1
    r2 = admin_client.get(
        f"{PREFIX}/admin/rooms/{room.room_id}/detail?batch_id={batch.batch_id}&page=2&page_size=20"
    ).json()["data"]
    assert len(r2["items"]) == 5


# ===================== 18.1 后台手动新增 =====================
def test_manual_create_json_with_number_success(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-10")
    claim(db, batch.batch_id, [room.room_id], "张三", "yellow")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={
            "batch_id": batch.batch_id, "asset_no": " 2091000501 ",
            "asset_type": "采集卡", "asset_name": "高清采集卡",
            "brand": "品牌A", "sku": "SKU1",
        },
    )
    assert r.status_code == 200
    d = r.json()["data"]
    rec = d["record"]
    assert rec["asset_no"] == "2091000501"  # trim，不转大小写
    assert rec["code_type"] == "manual" and rec["confidence"] == "manual"
    assert rec["status"] == "normal"
    assert rec["photographer_role"] == "tech"
    assert rec["photographer_name"] == "管理员"  # 缺省操作人
    assert rec["submitted_at"] is None
    assert rec["dup_handle_status"] == "pending"
    assert rec["ocr_raw_text"] is None
    assert rec["tag_photo_url"] is None  # 无照片
    # 认领类型快照
    assert rec["claim_type"] == "zone"
    assert d["duplicate"] is None and d["cross_batch_warning"] is False


def test_manual_create_no_claim_self_snapshot(admin_client, db):
    room = _rooms(db)[1]
    batch = _mk(db, "2026-08-11")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": batch.batch_id, "asset_no": "2091000502",
              "asset_type": "采集卡", "asset_name": "采集卡",
              "operator_name": "王队长"},
    )
    rec = r.json()["data"]["record"]
    assert rec["claim_type"] == "self"
    assert rec["photographer_name"] == "王队长"


def test_manual_create_no_batch_at106_4000(admin_client, db):
    """AT-106：系统无任何批次且未传 batch_id。"""
    room = _rooms(db)[0]
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"asset_no": "2091000503", "asset_type": "采集卡", "asset_name": "采集卡"},
    )
    assert r.status_code == 400
    assert r.json()["code"] == 4000
    assert "还没有任何批次" in r.json()["message"]


def test_manual_create_missing_type_name_4000(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-12")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": batch.batch_id, "asset_no": "2091000504", "asset_name": "名称"},
    )
    assert r.status_code == 400 and r.json()["code"] == 4000
    r2 = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": batch.batch_id, "asset_no": "2091000505", "asset_type": "采集卡"},
    )
    assert r2.status_code == 400 and r2.json()["code"] == 4000


def test_manual_create_closed_batch_4230(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-13")
    from app.services import batch_service
    batch_service.close_batch(db, batch.batch_id, "刘队长")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": batch.batch_id, "asset_no": "2091000506",
              "asset_type": "采集卡", "asset_name": "采集卡"},
    )
    assert r.status_code == 423
    assert r.json()["code"] == 4230


def test_manual_create_nonexistent_batch_4040(admin_client, db):
    room = _rooms(db)[0]
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": 99999999, "asset_no": "2091000507",
              "asset_type": "采集卡", "asset_name": "采集卡"},
    )
    assert r.status_code == 404 and r.json()["code"] == 4040


def test_manual_create_same_room_4090(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-14")
    make_record(db, batch, room, name="张三", asset_no="2091000600")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": batch.batch_id, "asset_no": "2091000600",
              "asset_type": "采集卡", "asset_name": "采集卡"},
    )
    assert r.status_code == 409
    j = r.json()
    assert j["code"] == 4090
    assert j["data"]["level"] == "same_room"
    assert j["data"]["existing"]["asset_no"] == "2091000600"


def test_manual_create_cross_room_duplicate_code(admin_client, db):
    rooms = _rooms(db)
    ra, rb = rooms[0], rooms[1]
    batch = _mk(db, "2026-08-15")
    make_record(db, batch, ra, name="张三", asset_no="2091000700")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{rb.room_id}/records",
        json={"batch_id": batch.batch_id, "asset_no": "2091000700",
              "asset_type": "采集卡", "asset_name": "采集卡"},
    )
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["record"]["status"] == "duplicate_code"
    assert d["duplicate"]["level"] == "cross_room"
    assert d["duplicate"]["ref_room_id"] == ra.room_id
    assert d["cross_batch_warning"] is False


def test_manual_create_cross_batch_warning(admin_client, db):
    room = _rooms(db)[0]
    b1 = _mk(db, "2026-08-16")
    b2 = _mk(db, "2026-08-17")
    make_record(db, b1, room, name="张三", asset_no="2091000800")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": b2.batch_id, "asset_no": "2091000800",
              "asset_type": "采集卡", "asset_name": "采集卡"},
    )
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["record"]["status"] == "normal"
    assert d["cross_batch_warning"] is True
    assert d["duplicate"]["level"] == "cross_batch"


def test_manual_create_no_code_json(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-18")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": batch.batch_id, "asset_no": "  ",
              "asset_type": "新类型XYZ", "asset_name": "无名设备"},
    )
    assert r.status_code == 200
    rec = r.json()["data"]["record"]
    assert rec["status"] == "no_code" and rec["code_type"] == "none"
    assert rec["asset_no"] is None and rec["tag_photo_url"] is None
    # 新类型 user 沉淀
    s = SessionLocal()
    try:
        item = s.query(AssetTypeDict).filter(AssetTypeDict.type_name == "新类型XYZ").one()
        assert item.source == "user" and item.enabled == 1
    finally:
        s.close()


def test_manual_create_json_damaged_requires_multipart_4000(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-19")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": batch.batch_id, "asset_type": "采集卡",
              "asset_name": "损坏设备", "is_damaged": 1, "damage_desc": "屏幕碎"},
    )
    assert r.status_code == 400
    assert r.json()["code"] == 4000
    assert "multipart" in r.json()["message"]


def test_manual_create_multipart_tag_photo(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-20")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        data={"batch_id": str(batch.batch_id), "asset_no": "2091000900",
              "asset_type": "采集卡", "asset_name": "采集卡"},
        files={"file": ("a.png", _png_bytes(), "image/png")},
    )
    assert r.status_code == 200
    rec = r.json()["data"]["record"]
    assert rec["tag_photo_url"] and rec["tag_photo_url"].endswith(".jpg")
    assert rec["tag_thumb_url"] and "_thumb.jpg" in rec["tag_thumb_url"]


def test_manual_create_multipart_damage_success(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-21")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        data={"batch_id": str(batch.batch_id), "asset_type": "采集卡",
              "asset_name": "损坏设备", "is_damaged": "1", "damage_desc": "外壳裂"},
        files={
            "file": ("a.png", _png_bytes((0, 0, 255)), "image/png"),
            "damage_files": ("d.png", _png_bytes((255, 255, 0)), "image/png"),
        },
    )
    assert r.status_code == 200
    rec = r.json()["data"]["record"]
    assert rec["is_damaged"] == 1 and rec["damage_desc"] == "外壳裂"
    assert len(rec["damage_photo_urls"]) == 1 and len(rec["damage_thumb_urls"]) == 1


def test_manual_create_multipart_damage_missing_photo_4000(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-22")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        data={"batch_id": str(batch.batch_id), "asset_type": "采集卡",
              "asset_name": "损坏设备", "is_damaged": "1", "damage_desc": "外壳裂"},
        files={"file": ("a.png", _png_bytes(), "image/png")},
    )
    assert r.status_code == 400 and r.json()["code"] == 4000


def test_manual_create_no_code_multipart_no_photo(admin_client, db):
    """F-19 无码后台补录：设备照片可空（AT-100），纯文本走 JSON。"""
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-23")
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": batch.batch_id, "asset_type": "采集卡", "asset_name": "无码设备"},
    )
    assert r.status_code == 200
    rec = r.json()["data"]["record"]
    assert rec["status"] == "no_code" and rec["tag_photo_url"] is None


def test_manual_create_requires_admin(client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-08-24")
    r = client.post(
        f"{PREFIX}/admin/rooms/{room.room_id}/records",
        json={"batch_id": batch.batch_id, "asset_no": "2091000999",
              "asset_type": "采集卡", "asset_name": "采集卡"},
    )
    assert r.status_code == 401 and r.json()["code"] == 4010
