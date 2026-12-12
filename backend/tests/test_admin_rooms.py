# -*- coding: utf-8 -*-
"""v0.3.1 任务D：5.7 房间强制级联软删 + 契约订正回归测试。

覆盖：空房 hard、4093 计数、current_batch 仅影响该批次且保留其他批次、noop、
4000/4040、all_history 后各视图不可见且详情 4040、同名重建不触发 4092、级联事务回滚。
新增房间 room_no 以 T 开头，由 conftest autouse 自动清理；批次/记录/认领亦每用例清空。
"""
import pytest

from app.db.models.device_record import DeviceRecord
from app.db.models.room import Room
from app.db.models.room_claim import RoomClaim
from app.db.session import SessionLocal
from tests.conftest import PREFIX, claim, make_record


def _mk_room(db, name, no, enabled=1, owner=None):
    r = Room(
        room_name=name, room_no=no, room_type="live_room", floor=1,
        owner_store_manager=owner, enabled=enabled, remark=None,
    )
    db.add(r)
    db.flush()
    return r


def _mk_batch(db, day, btype="full_zone"):
    from app.services import batch_service
    return batch_service.create_batch_manual(db, btype, day, None, "系统管理员")


def _fresh_room(db, room_id):
    db.expire_all()
    return db.get(Room, room_id)


# ===================== 5.7 空房物理硬删 =====================
def test_hard_delete_empty_room(admin_client, db):
    r = _mk_room(db, "T空房-H", "T9001")
    db.commit()
    rid = r.room_id

    resp = admin_client.delete(f"{PREFIX}/admin/rooms/{rid}")
    assert resp.status_code == 200
    j = resp.json()
    assert j["code"] == 0
    assert j["data"]["mode"] == "hard"
    assert j["data"]["room_id"] == rid
    assert j["data"]["deleted"] is True
    # 物理删除：行已不存在（get 绕过软删过滤）
    assert _fresh_room(db, rid) is None


# ===================== 5.7 非空无 force → 4093 计数 =====================
def test_4093_counts(admin_client, db):
    r = _mk_room(db, "T有记录-R", "T9002")
    b1 = _mk_batch(db, "2026-08-10")
    b2 = _mk_batch(db, "2026-08-11")
    make_record(db, b1, r, asset_no="A001")
    make_record(db, b1, r, asset_no="A002")
    make_record(db, b2, r, asset_no="A003")
    claim(db, b1.batch_id, [r.room_id], "王五")
    db.commit()

    # 不带 force → 4093
    resp = admin_client.delete(f"{PREFIX}/admin/rooms/{r.room_id}")
    assert resp.status_code == 409
    j = resp.json()
    assert j["code"] == 4093
    d = j["data"]
    assert d["room_id"] == r.room_id
    assert d["room_name"] == "T有记录-R"
    assert d["record_count"] == 3
    assert d["claim_count"] == 1
    assert d["batch_count"] == 2
    # 当天无 full_zone 批次 → current_batch 为 None
    assert d["current_batch"] is None
    # 房间未被删
    assert _fresh_room(db, r.room_id) is not None


# ===================== 5.7 current_batch 仅影响该批次 =====================
def test_current_batch_isolation(admin_client, db):
    r = _mk_room(db, "T多批次-C", "T9003")
    bA = _mk_batch(db, "2026-09-01")
    bB = _mk_batch(db, "2026-09-02")
    make_record(db, bA, r, asset_no="B101")
    make_record(db, bA, r, asset_no="B102")
    make_record(db, bB, r, asset_no="B201")
    claim(db, bA.batch_id, [r.room_id], "赵六")
    claim(db, bB.batch_id, [r.room_id], "赵六")
    db.commit()

    resp = admin_client.delete(
        f"{PREFIX}/admin/rooms/{r.room_id}?force=1&scope=current_batch&batch_id={bA.batch_id}"
    )
    assert resp.status_code == 200
    j = resp.json()
    assert j["data"]["mode"] == "current_batch"
    assert j["data"]["batch_id"] == bA.batch_id
    assert j["data"]["deleted_record_count"] == 2
    assert j["data"]["released_claim_count"] == 1

    # 房间仍 enabled、仍可见（5.3 详情 200，未软删）
    detail = admin_client.get(f"{PREFIX}/admin/rooms/{r.room_id}")
    assert detail.status_code == 200
    assert detail.json()["data"]["enabled"] == 1
    assert detail.json()["data"]["is_deleted"] == 0

    # bA 记录已软删、bB 记录保留
    db.expire_all()
    a_eff = db.query(DeviceRecord).filter(
        DeviceRecord.room_id == r.room_id,
        DeviceRecord.batch_id == bA.batch_id,
        DeviceRecord.is_deleted == 0,
    ).count()
    b_eff = db.query(DeviceRecord).filter(
        DeviceRecord.room_id == r.room_id,
        DeviceRecord.batch_id == bB.batch_id,
        DeviceRecord.is_deleted == 0,
    ).count()
    assert a_eff == 0
    assert b_eff == 1

    # bA 认领已释放、无 active
    active_a = db.query(RoomClaim).filter(
        RoomClaim.room_id == r.room_id,
        RoomClaim.batch_id == bA.batch_id,
        RoomClaim.status == "active",
    ).count()
    assert active_a == 0

    # bB 的 active 认领原样保留（其他批次数据/认领不受影响）
    active_b = db.query(RoomClaim).filter(
        RoomClaim.room_id == r.room_id,
        RoomClaim.batch_id == bB.batch_id,
        RoomClaim.status == "active",
    ).count()
    assert active_b == 1


# ===================== 5.7 current_batch 无数据 → noop =====================
def test_current_batch_noop(admin_client, db):
    r = _mk_room(db, "T空批-N", "T9004")
    bA = _mk_batch(db, "2026-09-10")
    bB = _mk_batch(db, "2026-09-11")
    # 只在 bB 有记录，bA 该房间无任何记录/认领
    make_record(db, bB, r, asset_no="C101")
    db.commit()

    resp = admin_client.delete(
        f"{PREFIX}/admin/rooms/{r.room_id}?force=1&scope=current_batch&batch_id={bA.batch_id}"
    )
    assert resp.status_code == 200
    j = resp.json()
    assert j["data"]["mode"] == "noop"
    assert j["data"]["deleted_record_count"] == 0
    assert j["data"]["released_claim_count"] == 0
    # bB 记录原样保留
    db.expire_all()
    b_eff = db.query(DeviceRecord).filter(
        DeviceRecord.room_id == r.room_id,
        DeviceRecord.batch_id == bB.batch_id,
        DeviceRecord.is_deleted == 0,
    ).count()
    assert b_eff == 1


# ===================== 5.7 非法/缺 scope、缺 batch_id → 4000 =====================
def test_4000_bad_scope(admin_client, db):
    r = _mk_room(db, "T参数-P", "T9005")
    b = _mk_batch(db, "2026-09-20")
    make_record(db, b, r, asset_no="D101")
    db.commit()
    rid = r.room_id

    # force=1 但缺 scope
    r1 = admin_client.delete(f"{PREFIX}/admin/rooms/{rid}?force=1")
    assert r1.status_code == 400
    assert r1.json()["code"] == 4000

    # force=1 scope 非法
    r2 = admin_client.delete(f"{PREFIX}/admin/rooms/{rid}?force=1&scope=bogus")
    assert r2.status_code == 400
    assert r2.json()["code"] == 4000

    # force=1 scope=current_batch 缺 batch_id
    r3 = admin_client.delete(f"{PREFIX}/admin/rooms/{rid}?force=1&scope=current_batch")
    assert r3.status_code == 400
    assert r3.json()["code"] == 4000


# ===================== 5.7 房间/批次不存在 → 4040 =====================
def test_4040_missing(admin_client, db):
    # 房间不存在
    r1 = admin_client.delete(f"{PREFIX}/admin/rooms/9999999?force=1&scope=all_history")
    assert r1.status_code == 404
    assert r1.json()["code"] == 4040

    # 批次不存在（current_batch）：房间须非空才会走到批次校验
    r = _mk_room(db, "T缺批-4", "T9006")
    b = _mk_batch(db, "2026-09-20")
    make_record(db, b, r, asset_no="H101")
    db.commit()
    r2 = admin_client.delete(
        f"{PREFIX}/admin/rooms/{r.room_id}?force=1&scope=current_batch&batch_id=9999999"
    )
    assert r2.status_code == 404
    assert r2.json()["code"] == 4040


# ===================== 5.7 all_history：软删后各视图不可见、详情 4040 =====================
def test_all_history_hides_everywhere(admin_client, db):
    r = _mk_room(db, "T全删-A", "T9007")
    bA = _mk_batch(db, "2026-10-01")
    bB = _mk_batch(db, "2026-10-02")
    make_record(db, bA, r, asset_no="E101")
    make_record(db, bB, r, asset_no="E201")
    claim(db, bA.batch_id, [r.room_id], "钱七")
    db.commit()
    rid = r.room_id

    resp = admin_client.delete(
        f"{PREFIX}/admin/rooms/{rid}?force=1&scope=all_history"
    )
    assert resp.status_code == 200
    j = resp.json()
    assert j["data"]["mode"] == "all_history"
    assert j["data"]["room_deleted"] is True
    assert j["data"]["deleted_record_count"] == 2
    assert j["data"]["released_claim_count"] == 1

    # 物理行仍在但 is_deleted=1
    db.expire_all()
    row = db.get(Room, rid)
    assert row.is_deleted == 1
    assert row.deleted_at is not None

    # 5.2 列表不含
    lst = admin_client.get(f"{PREFIX}/admin/rooms?page=1&page_size=100")
    ids = [x["room_id"] for x in lst.json()["data"]["items"]]
    assert rid not in ids

    # 5.3 详情 4040
    d = admin_client.get(f"{PREFIX}/admin/rooms/{rid}")
    assert d.status_code == 404
    assert d.json()["code"] == 4040

    # 17.1 详情 4040
    det = admin_client.get(f"{PREFIX}/admin/rooms/{rid}/detail")
    assert det.status_code == 404
    assert det.json()["code"] == 4040

    # 看板不含该房间
    dash = admin_client.get(f"{PREFIX}/admin/dashboard?batch_id={bA.batch_id}")
    drows = [x["room_id"] for x in dash.json()["data"]["rows"]]
    assert rid not in drows

    # H5 启用技术视图不含该房间
    h5 = admin_client.get(f"{PREFIX}/rooms/enabled?batch_id={bA.batch_id}")
    hids = [x["room_id"] for x in h5.json()["data"]["items"]]
    assert rid not in hids

    # all_history 后再删 → 4040（软删房间命中 id 即不存在）
    again = admin_client.delete(f"{PREFIX}/admin/rooms/{rid}?force=1&scope=all_history")
    assert again.status_code == 404
    assert again.json()["code"] == 4040


# ===================== all_history 后同名重建不触发 4092 =====================
def test_recreate_same_name_no_4092(admin_client, db):
    r = _mk_room(db, "T同名-R", "T9008")
    b = _mk_batch(db, "2026-10-10")
    make_record(db, b, r, asset_no="F101")
    db.commit()
    rid = r.room_id

    # all_history 软删
    admin_client.delete(f"{PREFIX}/admin/rooms/{rid}?force=1&scope=all_history")

    # 用同一 room_name 新建 → 成功（不触发 4092）
    resp = admin_client.post(
        f"{PREFIX}/admin/rooms",
        json={"room_name": "T同名-R", "room_no": "T9088", "room_type": "live_room", "enabled": 1},
    )
    assert resp.status_code in (200, 201)
    assert resp.json()["code"] == 0
    assert resp.json()["data"]["room_name"] == "T同名-R"


# ===================== 级联事务回滚 =====================
def test_cascade_rollback(db, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    # 用不抛服务器异常的 client，让未捕获异常走全局 handler 返回 500
    c = TestClient(app, raise_server_exceptions=False)
    c.post(f"{PREFIX}/admin/auth/login", json={"password": "change_me_admin"})

    r = _mk_room(db, "T回滚-X", "T9009")
    bA = _mk_batch(db, "2026-10-20")
    make_record(db, bA, r, asset_no="G101")
    claim(db, bA.batch_id, [r.room_id], "孙八")
    db.commit()
    rid = r.room_id

    # 让"释放认领"这一步失败，验证整事务回滚
    from app.repositories import claim_repo

    def boom(*a, **k):
        raise RuntimeError("模拟认领释放失败")

    monkeypatch.setattr(claim_repo, "release_active_by_room", boom)

    resp = c.delete(f"{PREFIX}/admin/rooms/{rid}?force=1&scope=all_history")
    # 内部异常 → 500（事务已回滚）
    assert resp.status_code == 500

    # 房间仍可见、记录仍有效、认领仍 active
    db.expire_all()
    row = db.get(Room, rid)
    assert row.is_deleted == 0
    eff = db.query(DeviceRecord).filter(
        DeviceRecord.room_id == rid, DeviceRecord.is_deleted == 0
    ).count()
    assert eff == 1
    active = db.query(RoomClaim).filter(
        RoomClaim.room_id == rid, RoomClaim.status == "active"
    ).count()
    assert active == 1


# ===================== 软删房间不可再被认领（get_by_ids 默认过滤收口） =====================
def test_soft_deleted_room_cannot_be_claimed(admin_client, db):
    r = _mk_room(db, "T禁认-S", "T9010")
    b = _mk_batch(db, "2026-11-01")
    make_record(db, b, r, asset_no="J101")
    db.commit()
    rid = r.room_id
    # all_history 软删
    admin_client.delete(f"{PREFIX}/admin/rooms/{rid}?force=1&scope=all_history")

    # 有效对照房间
    good = _mk_room(db, "T可认-G", "T9011")
    db.commit()

    # 对软删房间 POST /claims → get_by_ids 已过滤，视为不存在 → 既有 4040 分支
    resp = admin_client.post(
        f"{PREFIX}/claims",
        json={
            "batch_id": b.batch_id,
            "claimer_name": "测试员",
            "room_ids": [rid],
        },
    )
    assert resp.status_code == 404
    assert resp.json()["code"] == 4040

    # 软删房间不产生任何 active 认领
    db.expire_all()
    n = db.query(RoomClaim).filter(
        RoomClaim.room_id == rid, RoomClaim.status == "active"
    ).count()
    assert n == 0

    # 有效房间认领正常（不受软删房间影响）
    ok = admin_client.post(
        f"{PREFIX}/claims",
        json={
            "batch_id": b.batch_id,
            "claimer_name": "测试员",
            "room_ids": [good.room_id],
        },
    )
    assert ok.status_code == 200
    assert ok.json()["code"] == 0
    # admin_client 在独立连接提交了认领；结束本会话旧快照再查，避免 REPEATABLE READ 看不到
    db.rollback()
    g = db.query(RoomClaim).filter(
        RoomClaim.room_id == good.room_id, RoomClaim.status == "active"
    ).count()
    assert g == 1
