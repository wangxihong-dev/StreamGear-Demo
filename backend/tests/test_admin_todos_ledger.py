# -*- coding: utf-8 -*-
"""v0.3 19.1 待办工作台、20.1/20.2 台账搜索与历史轨迹测试。"""
import datetime

from app.db.models.room import Room
from app.repositories import room_repo
from tests.conftest import PREFIX, claim, make_record


def _mk(db, day, btype="full_zone"):
    from app.services import batch_service
    return batch_service.create_batch_manual(db, btype, day, None, "系统管理员")


def _rooms(db):
    return db.query(Room).filter(Room.enabled == 1).order_by(Room.room_id).all()


def _make(db, batch, room, **extra):
    """make_record 后再补 need_recheck/submitted_at/dup_handle 等 v0.3 字段。"""
    base_keys = ("name", "asset_no", "status", "is_damaged", "code_type",
                 "confidence", "asset_type", "asset_name")
    base = {k: v for k, v in extra.items() if k in base_keys}
    rec = make_record(db, batch, room, **base)
    for k, v in extra.items():
        if k not in base_keys:
            setattr(rec, k, v)
    db.commit()
    db.refresh(rec)
    return rec


# ===================== 19.1 待办 =====================
def test_todos_no_batch_today_zeros(admin_client, db):
    r = admin_client.get(f"{PREFIX}/admin/todos")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["batch_id"] is None
    assert data["counts"] == {
        "uncertain": 0, "duplicate_code": 0, "no_code": 0,
        "damaged": 0, "recheck": 0, "unsubmitted": 0,
    }
    assert data["items"] == []


def test_todos_counts_and_overlap(admin_client, db):
    rooms = _rooms(db)
    batch = _mk(db, "2026-10-01")  # 非当天，显式传
    _make(db, batch, rooms[0], asset_no="2091910001", status="uncertain", is_damaged=1)
    _make(db, batch, rooms[1], asset_no="2091910002", status="duplicate_code",
          dup_handle_status="pending")
    _make(db, batch, rooms[2], asset_no="2091910003", status="duplicate_code",
          dup_handle_status="resolved")
    _make(db, batch, rooms[3], asset_no=None, status="no_code", code_type="none")
    _make(db, batch, rooms[4], asset_no="2091910004", status="normal", need_recheck=1)
    _make(db, batch, rooms[5], asset_no="2091910005", status="normal", is_damaged=1)

    r = admin_client.get(f"{PREFIX}/admin/todos", params={"batch_id": batch.batch_id})
    counts = r.json()["data"]["counts"]
    assert counts["uncertain"] == 1
    assert counts["duplicate_code"] == 1          # resolved 不计数
    assert counts["no_code"] == 1
    assert counts["damaged"] == 2                 # uncertain 损坏 + 纯损坏
    assert counts["recheck"] == 2                 # uncertain + need_recheck
    # full_zone：启用房间全部未认领/未提交
    enabled_n = len(room_repo.list_enabled(db))
    assert counts["unsubmitted"] == enabled_n


def test_todos_duplicate_handled_disappears(admin_client, db):
    rooms = _rooms(db)
    batch = _mk(db, "2026-10-02")
    _make(db, batch, rooms[0], asset_no="2091910010", status="duplicate_code",
          dup_handle_status="pending")
    r = admin_client.get(f"{PREFIX}/admin/todos", params={
        "batch_id": batch.batch_id, "type": "duplicate_code"})
    assert r.json()["data"]["total"] == 1

    # 经 18.3 处理为 resolved 后从待办消失（AT-113）
    rid = r.json()["data"]["items"][0]["record_id"]
    done = admin_client.put(
        f"{PREFIX}/admin/records/{rid}/dup-handle",
        json={"operator_name": "管理员", "dup_handle_status": "resolved"})
    assert done.status_code == 200
    r2 = admin_client.get(f"{PREFIX}/admin/todos", params={
        "batch_id": batch.batch_id, "type": "duplicate_code"})
    assert r2.json()["data"]["total"] == 0


def test_todos_record_items_shape_and_jump(admin_client, db):
    rooms = _rooms(db)
    batch = _mk(db, "2026-10-03")
    _make(db, batch, rooms[0], asset_no="20249?001", status="uncertain")
    r = admin_client.get(f"{PREFIX}/admin/todos", params={
        "batch_id": batch.batch_id, "type": "uncertain"})
    data = r.json()["data"]
    assert data["type"] == "uncertain" and data["total"] == 1
    it = data["items"][0]
    assert it["todo_type"] == "uncertain"
    assert it["jump"] == {"batch_id": batch.batch_id,
                          "room_id": rooms[0].room_id, "record_id": it["record_id"]}
    # 非重复类型，重复字段置 null
    assert it["dup_handle_status"] is None and it["duplicate_ref_room"] is None


def test_todos_unsubmitted_full_zone(admin_client, db):
    rooms = _rooms(db)
    ra, rb, rc = rooms[0], rooms[1], rooms[2]
    batch = _mk(db, "2026-10-04")
    # A 被李四认领但未提交（claim 即可，无记录也是 claimed）
    claim(db, batch.batch_id, [ra.room_id], "李四", "red")
    # C 已提交：认领 + 有记录且 submitted_at
    claim(db, batch.batch_id, [rc.room_id], "王五", "green")
    _make(db, batch, rc, asset_no="2091910030",
          submitted_at=datetime.datetime.now())

    enabled_n = len(room_repo.list_enabled(db))
    r = admin_client.get(f"{PREFIX}/admin/todos", params={"batch_id": batch.batch_id})
    assert r.json()["data"]["counts"]["unsubmitted"] == enabled_n - 1  # C 已提交

    items = admin_client.get(f"{PREFIX}/admin/todos", params={
        "batch_id": batch.batch_id, "type": "unsubmitted",
        "page_size": 100}).json()["data"]["items"]
    by_room = {it["room_id"]: it for it in items}
    assert rc.room_id not in by_room                    # 已提交不在
    a = by_room[ra.room_id]
    assert a["room_state"] == "claimed" and a["claimer_name"] == "李四"
    assert a["jump"]["record_id"] is None
    b = by_room[rb.room_id]
    assert b["room_state"] == "unclaimed" and b["claimer_name"] is None


def test_todos_unsubmitted_daily(admin_client, db):
    from app.services import batch_service
    rooms = _rooms(db)
    batch = batch_service.get_or_create_daily(db)
    # A 有记录未提交 → daily claimed（应催办）；B 已提交
    _make(db, batch, rooms[0], asset_no="2091910040")
    _make(db, batch, rooms[1], asset_no="2091910041",
          submitted_at=datetime.datetime.now())
    r = admin_client.get(f"{PREFIX}/admin/todos", params={
        "batch_id": batch.batch_id, "type": "unsubmitted", "page_size": 100})
    data = r.json()["data"]
    assert data["counts"]["unsubmitted"] == 1
    assert data["items"][0]["room_id"] == rooms[0].room_id


def test_todos_invalid_type_4000(admin_client, db):
    batch = _mk(db, "2026-10-05")
    r = admin_client.get(f"{PREFIX}/admin/todos", params={
        "batch_id": batch.batch_id, "type": "bogus"})
    assert r.status_code == 400 and r.json()["code"] == 4000


def test_todos_requires_admin(client, db):
    r = client.get(f"{PREFIX}/admin/todos")
    assert r.status_code == 401 and r.json()["code"] == 4010


# ===================== 20.1 台账搜索 =====================
def _setup_ledger(db):
    rooms = _rooms(db)
    b1 = _mk(db, "2026-09-01")
    b2 = _mk(db, "2026-09-02")
    no = "2091990001"
    r1 = _make(db, b1, rooms[0], asset_no=no, asset_name="圆刚采集卡",
               asset_type="采集卡", shot_at=datetime.datetime(2026, 9, 1, 10, 0, 0))
    r2 = _make(db, b2, rooms[1], asset_no=no, asset_name="圆刚采集卡",
               asset_type="采集卡", shot_at=datetime.datetime(2026, 9, 2, 10, 0, 0),
               room_name_snapshot="7212")
    # 无码（仅 b2）
    nc = _make(db, b2, rooms[2], asset_no=None, code_type="none", status="no_code",
               asset_type="散热器", asset_name="黑色立式散热器")
    # b1 软删记录应排除
    soft = _make(db, b1, rooms[3], asset_no=no, asset_name="圆刚采集卡")
    soft.is_deleted = 1
    soft.deleted_at = datetime.datetime.now()
    db.commit()
    return b1, b2, rooms, r1, r2, nc


def test_ledger_search_coded_group_latest(admin_client, db):
    b1, b2, rooms, r1, r2, nc = _setup_ledger(db)
    r = admin_client.get(f"{PREFIX}/admin/ledger/search",
                         params={"keyword": "2091990001", "batch_id": b2.batch_id})
    data = r.json()["data"]
    # 有码 1 行（最新 b2）+ 无码 0（编号关键词不匹配散热器）
    coded = [i for i in data["items"] if i["trackable"]]
    assert len(coded) == 1
    row = coded[0]
    assert row["batch_id"] == b2.batch_id and row["record_id"] == r2.record_id
    assert row["room_name"] == "7212"             # 优先快照
    assert row["trackable"] is True and row["asset_no"] == "2091990001"


def test_ledger_search_nocode_only_batch(admin_client, db):
    b1, b2, rooms, r1, r2, nc = _setup_ledger(db)
    # 限定 b2：无码命中
    r = admin_client.get(f"{PREFIX}/admin/ledger/search",
                         params={"keyword": "散热器", "batch_id": b2.batch_id})
    items = [i for i in r.json()["data"]["items"] if not i["trackable"]]
    assert len(items) == 1
    assert items[0]["record_id"] == nc.record_id and items[0]["asset_no"] is None
    # 无当天 full_zone 且不传 batch_id：无码不返回
    r2 = admin_client.get(f"{PREFIX}/admin/ledger/search",
                          params={"keyword": "散热器"})
    assert all(i["trackable"] for i in r2.json()["data"]["items"])


def test_ledger_search_blank_keyword_4000(admin_client, db):
    r = admin_client.get(f"{PREFIX}/admin/ledger/search", params={"keyword": "  "})
    assert r.status_code == 400 and r.json()["code"] == 4000


def test_ledger_search_excludes_soft_deleted_batch(admin_client, db):
    from app.services import batch_service
    rooms = _rooms(db)
    b1 = _mk(db, "2026-09-10")
    b3 = _mk(db, "2026-09-11")
    _make(db, b1, rooms[0], asset_no="2091990099", asset_name="独占设备",
          shot_at=datetime.datetime(2026, 9, 10, 10, 0, 0))
    _make(db, b3, rooms[1], asset_no="2091990099", asset_name="独占设备",
          shot_at=datetime.datetime(2026, 9, 11, 10, 0, 0))
    # 级联软删 b3（含记录）
    batch_service.delete_batch(db, b3.batch_id, force=1, operator_name="系统管理员")
    r = admin_client.get(f"{PREFIX}/admin/ledger/search",
                         params={"keyword": "2091990099"})
    items = r.json()["data"]["items"]
    assert len(items) == 1 and items[0]["batch_id"] == b1.batch_id


# ===================== 20.2 历史轨迹 =====================
def test_ledger_history_order(admin_client, db):
    b1, b2, rooms, r1, r2, nc = _setup_ledger(db)
    r = admin_client.get(f"{PREFIX}/admin/ledger/history",
                         params={"asset_no": "2091990001"})
    data = r.json()["data"]
    assert data["asset_no"] == "2091990001" and data["total"] == 2
    ids = [it["record_id"] for it in data["items"]]
    assert ids == [r2.record_id, r1.record_id]     # shot_at 倒序
    first = data["items"][0]
    assert first["batch_type"] == "full_zone" and first["photographer_role"] == "tech"
    assert "submitted_at" in first and "batch_name" in first


def test_ledger_history_empty_4000(admin_client, db):
    r = admin_client.get(f"{PREFIX}/admin/ledger/history", params={"asset_no": "  "})
    assert r.status_code == 400 and r.json()["code"] == 4000
    assert "无码" in r.json()["message"]


def test_ledger_requires_admin(client, db):
    r = client.get(f"{PREFIX}/admin/ledger/search", params={"keyword": "x"})
    assert r.status_code == 401 and r.json()["code"] == 4010
