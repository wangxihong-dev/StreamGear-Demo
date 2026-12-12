# -*- coding: utf-8 -*-
"""批次创建、关闭、重开、删除与主机照片计数测试。"""
import io
import datetime

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.db.models.stocktake import Stocktake
from app.db.models.device_record import DeviceRecord
from app.db.models.room_claim import RoomClaim
from app.repositories import batch_repo
from app.main import app
from tests.conftest import PREFIX, seed_rooms, claim, make_record


def _png_bytes(color=(255, 0, 0)):
    from PIL import Image

    im = Image.new("RGB", (16, 16), color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _today():
    return datetime.date.today().strftime("%Y-%m-%d")


def _mk(db, day, btype="full_zone"):
    """用测试会话创建批次（与后续 claim/record 同会话可见）。"""
    from app.services import batch_service
    return batch_service.create_batch_manual(db, btype, day, None, "系统管理员")


# ---------------- 4.5 自主创建 / 4096 ----------------
def test_create_manual_default_name_and_4096(admin_client):
    day = "2026-07-15"
    r = admin_client.post(
        f"{PREFIX}/admin/batches",
        json={"batch_type": "full_zone", "batch_date": day},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["code"] == 0
    assert d["data"]["batch_name"] == "集中盘点 2026-07-15"
    assert d["data"]["is_deleted"] == 0
    bid = d["data"]["batch_id"]

    # 同日期同类型再建 → 4096
    r2 = admin_client.post(
        f"{PREFIX}/admin/batches",
        json={"batch_type": "full_zone", "batch_date": day, "batch_name": "另一个"},
    )
    assert r2.status_code == 409
    j2 = r2.json()
    assert j2["code"] == 4096
    # v0.3.1 契约订正：4096 data 为完整 Batch DTO（与 4.5 成功返回同一序列化），不是三字段
    assert j2["data"]["batch_id"] == bid
    assert j2["data"]["batch_name"] == "集中盘点 2026-07-15"
    assert j2["data"]["batch_type"] == "full_zone"
    assert j2["data"]["batch_date"] == day
    assert j2["data"]["status"] == "open"
    assert j2["data"]["is_deleted"] == 0

    # 不同类型同日可建
    r3 = admin_client.post(
        f"{PREFIX}/admin/batches",
        json={"batch_type": "daily", "batch_date": day},
    )
    assert r3.json()["code"] == 0
    assert r3.json()["data"]["batch_name"] == "店长自查 2026-07-15"


def test_create_manual_requires_admin(client):
    """4.5 无 admin cookie → 4010。"""
    r = client.post(
        f"{PREFIX}/admin/batches",
        json={"batch_type": "full_zone", "batch_date": "2026-07-16"},
    )
    assert r.status_code == 401
    assert r.json()["code"] == 4010


def test_create_manual_bad_date_4000(admin_client):
    r = admin_client.post(
        f"{PREFIX}/admin/batches",
        json={"batch_type": "full_zone", "batch_date": "2026-13-01"},
    )
    assert r.status_code == 400
    assert r.json()["code"] == 4000


# ---------------- 4.6 重开 ----------------
def test_reopen_and_idempotent(admin_client):
    day = "2026-07-17"
    bid = admin_client.post(
        f"{PREFIX}/admin/batches",
        json={"batch_type": "full_zone", "batch_date": day},
    ).json()["data"]["batch_id"]
    # 关闭
    admin_client.post(f"{PREFIX}/admin/batches/{bid}/close", json={"closed_by_name": "刘队长"})
    assert admin_client.get(f"{PREFIX}/batches/{bid}").json()["data"]["status"] == "closed"
    # 重开
    r = admin_client.post(f"{PREFIX}/admin/batches/{bid}/reopen")
    assert r.json()["code"] == 0
    assert r.json()["data"]["status"] == "open"
    assert r.json()["data"]["closed_at"] is None
    # open 再重开幂等
    r2 = admin_client.post(f"{PREFIX}/admin/batches/{bid}/reopen")
    assert r2.json()["code"] == 0
    assert r2.json()["data"]["status"] == "open"


# ---------------- 4.7 空硬删 / 4095 / force 级联 ----------------
def test_empty_batch_hard_delete(admin_client):
    day = "2026-07-18"
    bid = admin_client.post(
        f"{PREFIX}/admin/batches",
        json={"batch_type": "full_zone", "batch_date": day},
    ).json()["data"]["batch_id"]
    r = admin_client.delete(f"{PREFIX}/admin/batches/{bid}")
    assert r.status_code == 200
    assert r.json()["data"]["deleted_type"] == "hard"
    s = SessionLocal()
    try:
        assert batch_repo.get_by_id(s, bid, include_deleted=True) is None
    finally:
        s.close()


def test_empty_batch_hard_delete_with_only_host_photos_is_blocked(admin_client, db):
    """只有独立主机照片的批次也属于非空批次，不允许误硬删。"""
    from app.db.models.host_photo import HostPhoto
    from app.db.models.room import Room
    room = db.query(Room).order_by(Room.room_id).first()
    day = "2026-07-19"
    batch = _mk(db, day)
    db.add(HostPhoto(batch_id=batch.batch_id, room_id=room.room_id,
                     photographer_role="tech", photographer_name="张三",
                     photo_path="host/test.jpg", thumb_path="host/test-thumb.jpg",
                     shot_at=datetime.datetime.now()))
    db.commit()
    response = admin_client.delete(f"{PREFIX}/admin/batches/{batch.batch_id}")
    assert response.status_code == 409
    assert response.json()["code"] == 4095
    assert response.json()["data"]["host_photo_count"] == 1


def test_nonempty_delete_4095_with_counts(admin_client, db):
    from app.db.models.room import Room
    room = db.query(Room).order_by(Room.room_id).first()
    day = "2026-07-20"
    batch = _mk(db, day)
    bid = batch.batch_id
    claim(db, bid, [room.room_id], "张三", "yellow")
    make_record(db, batch, room, name="张三")

    r = admin_client.delete(f"{PREFIX}/admin/batches/{bid}")
    assert r.status_code == 409
    j = r.json()
    assert j["code"] == 4095
    assert j["data"]["device_count"] == 1
    assert j["data"]["claim_count"] == 1
    # 拒绝后批次仍在、仍有效
    s = SessionLocal()
    try:
        assert batch_repo.get_by_id(s, bid) is not None
    finally:
        s.close()


def test_force_cascade_soft_delete(admin_client, db):
    from app.db.models.room import Room
    room = db.query(Room).order_by(Room.room_id).offset(1).first()
    day = "2026-07-21"
    batch = _mk(db, day)
    bid = batch.batch_id
    claim(db, bid, [room.room_id], "李四", "green")
    rec = make_record(db, batch, room, name="李四", asset_no="2091000099")

    r = admin_client.delete(f"{PREFIX}/admin/batches/{bid}?force=1")
    assert r.status_code == 200
    j = r.json()
    assert j["code"] == 0
    assert j["data"]["deleted_type"] == "soft"

    s = SessionLocal()
    try:
        # 有效查询不到，但 include_deleted 能查到且 is_deleted=1
        assert batch_repo.get_by_id(s, bid) is None
        soft = batch_repo.get_by_id(s, bid, include_deleted=True)
        assert soft is not None and soft.is_deleted == 1 and soft.deleted_at is not None
        # 记录被软删、认领被释放
        sr = s.get(DeviceRecord, rec.record_id)
        assert sr.is_deleted == 1 and sr.deleted_at is not None and sr.deleted_by_name == "系统管理员"
        c = s.query(RoomClaim).filter(RoomClaim.batch_id == bid).one()
        assert c.status == "released"
        # 详情接口对软删批次 4040
        c2 = TestClient(app)
        rr = c2.get(f"{PREFIX}/batches/{bid}")
        assert rr.status_code == 404
        assert rr.json()["code"] == 4040
    finally:
        s.close()


def test_rebuild_after_soft_delete_at89(admin_client):
    """AT-89：软删后同日期同类型可重建（active_key 允许多个 NULL）。"""
    day = "2026-07-22"
    b1 = admin_client.post(
        f"{PREFIX}/admin/batches",
        json={"batch_type": "full_zone", "batch_date": day},
    ).json()["data"]["batch_id"]
    admin_client.delete(f"{PREFIX}/admin/batches/{b1}?force=1")
    # 重建
    r = admin_client.post(
        f"{PREFIX}/admin/batches",
        json={"batch_type": "full_zone", "batch_date": day},
    )
    assert r.status_code == 200
    assert r.json()["code"] == 0
    b2 = r.json()["data"]["batch_id"]
    assert b2 != b1
    cur = admin_client.get(f"{PREFIX}/batches/current?batch_type=full_zone").json()
    # current 只看当天；这里用显式日期建的批次不在“今天”，故直接验详情
    assert admin_client.get(f"{PREFIX}/batches/{b2}").json()["data"]["batch_id"] == b2


# ---------------- 4.10 详情 H5 只读 ----------------
def test_batch_detail_h5_and_missing(client):
    # 不存在 → 4040
    r = client.get(f"{PREFIX}/batches/99999999")
    assert r.status_code == 404
    assert r.json()["code"] == 4040
