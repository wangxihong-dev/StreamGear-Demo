# -*- coding: utf-8 -*-
"""v0.3 18.2 后台编辑补全、18.3 重复编码处理测试。"""
import datetime
import io
import json

from app.db.models.room import Room
from app.db.models.asset_type_dict import AssetTypeDict
from app.db.session import SessionLocal
from app.services import storage_service
from app.services.serializers import rel_from_photo_url
from tests.conftest import PREFIX, make_record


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


def _disk_exists(url):
    if not url:
        return False
    return storage_service.absolute_path(rel_from_photo_url(url)).exists()


def _create_json(admin_client, room_id, batch_id, **over):
    body = {
        "batch_id": batch_id, "asset_no": "2091000010",
        "asset_type": "采集卡", "asset_name": "采集卡",
    }
    body.update(over)
    r = admin_client.post(f"{PREFIX}/admin/rooms/{room_id}/records", json=body)
    assert r.status_code == 200, r.text
    return r.json()["data"]["record"]


def _create_damaged(admin_client, room_id, batch_id, damage_n=1, with_tag=True):
    """经 18.1 multipart 创建损坏记录（含 damage_n 张损坏图）。"""
    files = [("damage_files", (f"d{i}.png", _png_bytes((200, i, 0)), "image/png"))
             for i in range(damage_n)]
    if with_tag:
        files.append(("file", ("tag.png", _png_bytes((0, 0, 200)), "image/png")))
    data = {
        "batch_id": str(batch_id), "asset_type": "采集卡", "asset_name": "损坏设备",
        "is_damaged": "1", "damage_desc": "外壳裂",
    }
    r = admin_client.post(
        f"{PREFIX}/admin/rooms/{room_id}/records", data=data, files=files
    )
    assert r.status_code == 200, r.text
    return r.json()["data"]["record"]


# ===================== 18.2 文本与查重 =====================
def test_update_text_fields(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-01")
    rec = _create_json(admin_client, room.room_id, batch.batch_id)
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        json={"operator_name": "王队长", "asset_name": "新名称", "brand": "B", "sku": "S"},
    )
    assert r.status_code == 200
    rec = r.json()["data"]["record"]
    assert rec["asset_name"] == "新名称" and rec["brand"] == "B" and rec["sku"] == "S"


def test_update_change_no_same_room_4090(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-02")
    target = _create_json(admin_client, room.room_id, batch.batch_id, asset_no="2091000011")
    make_record(db, batch, room, name="张三", asset_no="2091000012")
    r = admin_client.put(
        f"{PREFIX}/admin/records/{target['record_id']}",
        json={"operator_name": "管理员", "asset_no": "2091000012"},
    )
    assert r.status_code == 409 and r.json()["code"] == 4090


def test_update_change_no_cross_room(admin_client, db):
    rooms = _rooms(db)
    ra, rb = rooms[0], rooms[1]
    batch = _mk(db, "2026-09-03")
    make_record(db, batch, ra, name="张三", asset_no="2091000020")
    target = _create_json(admin_client, rb.room_id, batch.batch_id, asset_no="2091000021")
    r = admin_client.put(
        f"{PREFIX}/admin/records/{target['record_id']}",
        json={"operator_name": "管理员", "asset_no": "2091000020"},
    )
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["record"]["status"] == "duplicate_code"
    assert d["duplicate"]["level"] == "cross_room"


def test_update_change_no_cross_batch(admin_client, db):
    room = _rooms(db)[0]
    b1 = _mk(db, "2026-09-04")
    b2 = _mk(db, "2026-09-05")
    make_record(db, b1, room, name="张三", asset_no="2091000030")
    target = _create_json(admin_client, room.room_id, b2.batch_id, asset_no="2091000031")
    r = admin_client.put(
        f"{PREFIX}/admin/records/{target['record_id']}",
        json={"operator_name": "管理员", "asset_no": "2091000030"},
    )
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["cross_batch_warning"] is True
    assert d["record"]["status"] == "normal"


def test_update_new_type_settle(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-06")
    rec = _create_json(admin_client, room.room_id, batch.batch_id)
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        json={"operator_name": "管理员", "asset_type": "全新类型ABC"},
    )
    assert r.status_code == 200
    s = SessionLocal()
    try:
        assert s.query(AssetTypeDict).filter(
            AssetTypeDict.type_name == "全新类型ABC").one().source == "user"
    finally:
        s.close()


# ===================== 18.2 损坏照片 =====================
def test_update_mark_damaged_multipart(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-07")
    rec = _create_json(admin_client, room.room_id, batch.batch_id)
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        data={"operator_name": "管理员", "is_damaged": "1", "damage_desc": "屏幕碎"},
        files={"damage_files": ("d.png", _png_bytes(), "image/png")},
    )
    assert r.status_code == 200
    rec = r.json()["data"]["record"]
    assert rec["is_damaged"] == 1 and rec["damage_desc"] == "屏幕碎"
    assert len(rec["damage_photo_urls"]) == 1
    assert _disk_exists(rec["damage_photo_urls"][0])


def test_update_mark_damaged_json_undamaged_4000(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-08")
    rec = _create_json(admin_client, room.room_id, batch.batch_id)
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        json={"operator_name": "管理员", "is_damaged": 1, "damage_desc": "屏幕碎"},
    )
    assert r.status_code == 400 and r.json()["code"] == 4000
    assert "multipart" in r.json()["message"]


def test_update_cancel_damage_clears_and_deletes(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-09")
    rec = _create_damaged(admin_client, room.room_id, batch.batch_id, damage_n=2)
    urls = list(rec["damage_photo_urls"])
    assert all(_disk_exists(u) for u in urls)
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        data={"operator_name": "管理员", "is_damaged": "0"},
    )
    assert r.status_code == 200
    rec = r.json()["data"]["record"]
    assert rec["is_damaged"] == 0 and rec["damage_desc"] is None
    assert rec["damage_photo_urls"] == []
    assert not any(_disk_exists(u) for u in urls)


def test_update_damage_keep_one_add_one(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-10")
    rec = _create_damaged(admin_client, room.room_id, batch.batch_id, damage_n=2)
    keep_url = rec["damage_photo_urls"][0]
    remove_url = rec["damage_photo_urls"][1]
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        data={"operator_name": "管理员", "is_damaged": "1",
              "keep_damage_urls": json.dumps([keep_url])},
        files={"damage_files": ("new.png", _png_bytes((1, 99, 99)), "image/png")},
    )
    assert r.status_code == 200, r.text
    urls = r.json()["data"]["record"]["damage_photo_urls"]
    assert len(urls) == 2
    assert urls[0] == keep_url          # 保留在前
    assert _disk_exists(keep_url)
    assert not _disk_exists(remove_url)  # 不在保留集的旧图删盘
    assert _disk_exists(urls[1])         # 新增存在


def test_update_damage_clear_all_while_marked_4000(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-11")
    rec = _create_damaged(admin_client, room.room_id, batch.batch_id, damage_n=1)
    url = rec["damage_photo_urls"][0]
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        data={"operator_name": "管理员", "is_damaged": "1",
              "keep_damage_urls": json.dumps([])},
    )
    assert r.status_code == 400 and r.json()["code"] == 4000
    # 失败回滚：旧图仍在
    assert _disk_exists(url)


def test_update_damaged_missing_desc_4000(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-12")
    rec = _create_json(admin_client, room.room_id, batch.batch_id)
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        data={"operator_name": "管理员", "is_damaged": "1"},
        files={"damage_files": ("d.png", _png_bytes(), "image/png")},
    )
    assert r.status_code == 400 and r.json()["code"] == 4000


# ===================== 18.2 标签照补传/更换 =====================
def test_update_tag_replace_deletes_old(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-13")
    rec = _create_damaged(admin_client, room.room_id, batch.batch_id, with_tag=True)
    old_tag = rec["tag_photo_url"]
    assert _disk_exists(old_tag)
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        data={"operator_name": "管理员"},
        files={"tag_file": ("new.png", _png_bytes((5, 5, 5)), "image/png")},
    )
    assert r.status_code == 200
    new_tag = r.json()["data"]["record"]["tag_photo_url"]
    assert new_tag != old_tag
    assert _disk_exists(new_tag)
    assert not _disk_exists(old_tag)


def test_update_tag_add_to_photo_less(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-14")
    rec = _create_json(admin_client, room.room_id, batch.batch_id)  # 无照片
    assert rec["tag_photo_url"] is None
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        data={"operator_name": "管理员"},
        files={"tag_file": ("add.png", _png_bytes((7, 7, 7)), "image/png")},
    )
    assert r.status_code == 200
    assert _disk_exists(r.json()["data"]["record"]["tag_photo_url"])


# ===================== 18.2 权限/状态 =====================
def test_update_closed_batch_4230(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-15")
    rec = _create_json(admin_client, room.room_id, batch.batch_id)
    from app.services import batch_service
    batch_service.close_batch(db, batch.batch_id, "刘队长")
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec['record_id']}",
        json={"operator_name": "管理员", "asset_name": "改名"},
    )
    assert r.status_code == 423 and r.json()["code"] == 4230


def test_update_deleted_record_4040(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-16")
    rec = make_record(db, batch, room, name="张三")
    rec.is_deleted = 1
    rec.deleted_at = datetime.datetime.now()
    db.commit()
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec.record_id}",
        json={"operator_name": "管理员", "asset_name": "改名"},
    )
    assert r.status_code == 404 and r.json()["code"] == 4040


def test_update_requires_admin(client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-17")
    rec = make_record(db, batch, room, name="张三")
    r = client.put(
        f"{PREFIX}/admin/records/{rec.record_id}",
        json={"operator_name": "管理员", "asset_name": "改名"},
    )
    assert r.status_code == 401 and r.json()["code"] == 4010


# ===================== 18.3 重复编码处理 =====================
def _dup_record(db, batch, room, **kw):
    return make_record(db, batch, room, name="张三",
                       asset_no="2091000090", status="duplicate_code", **kw)


def test_dup_handle_relabeled(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-20")
    rec = _dup_record(db, batch, room)
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec.record_id}/dup-handle",
        json={"operator_name": "演示作者", "dup_handle_status": "relabeled",
              "dup_handle_remark": "已贴新码 2091070760"},
    )
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["dup_handle_status"] == "relabeled"
    assert d["dup_handle_by_name"] == "演示作者"
    assert d["dup_handle_at"] is not None
    assert d["dup_handle_remark"] == "已贴新码 2091070760"
    # 不改 status
    assert d["status"] == "duplicate_code"


def test_dup_handle_non_duplicate_4094(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-21")
    rec = make_record(db, batch, room, name="张三", status="normal")
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec.record_id}/dup-handle",
        json={"operator_name": "管理员", "dup_handle_status": "resolved"},
    )
    assert r.status_code == 409 and r.json()["code"] == 4094


def test_dup_handle_revert_pending_clears_by_keeps_remark(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-22")
    rec = _dup_record(db, batch, room)
    url = f"{PREFIX}/admin/records/{rec.record_id}/dup-handle"
    admin_client.put(url, json={"operator_name": "演示作者", "dup_handle_status": "resolved",
                                "dup_handle_remark": "备注保留"})
    r = admin_client.put(url, json={"operator_name": "演示作者", "dup_handle_status": "pending"})
    d = r.json()["data"]
    assert d["dup_handle_status"] == "pending"
    assert d["dup_handle_by_name"] is None and d["dup_handle_at"] is None
    assert d["dup_handle_remark"] == "备注保留"


def test_dup_handle_closed_batch_allowed(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-23")
    rec = _dup_record(db, batch, room)
    from app.services import batch_service
    batch_service.close_batch(db, batch.batch_id, "刘队长")
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec.record_id}/dup-handle",
        json={"operator_name": "管理员", "dup_handle_status": "resolved"},
    )
    assert r.status_code == 200
    assert r.json()["data"]["dup_handle_status"] == "resolved"


def test_dup_handle_invalid_status_4000(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-24")
    rec = _dup_record(db, batch, room)
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec.record_id}/dup-handle",
        json={"operator_name": "管理员", "dup_handle_status": "bogus"},
    )
    assert r.status_code in (400, 422)
    assert r.json()["code"] in (4000, 422)


def test_dup_handle_deleted_4040(admin_client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-25")
    rec = _dup_record(db, batch, room)
    rec.is_deleted = 1
    rec.deleted_at = datetime.datetime.now()
    db.commit()
    r = admin_client.put(
        f"{PREFIX}/admin/records/{rec.record_id}/dup-handle",
        json={"operator_name": "管理员", "dup_handle_status": "resolved"},
    )
    assert r.status_code == 404 and r.json()["code"] == 4040


def test_dup_handle_requires_admin(client, db):
    room = _rooms(db)[0]
    batch = _mk(db, "2026-09-26")
    rec = _dup_record(db, batch, room)
    r = client.put(
        f"{PREFIX}/admin/records/{rec.record_id}/dup-handle",
        json={"operator_name": "管理员", "dup_handle_status": "resolved"},
    )
    assert r.status_code == 401 and r.json()["code"] == 4010
