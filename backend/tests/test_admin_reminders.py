# -*- coding: utf-8 -*-
"""v0.3 21.1 未提交催办文案测试（纯文本，不发送）。"""
import datetime

from app.db.models.room import Room
from tests.conftest import PREFIX, claim, make_record


def _mk(db, day, btype="full_zone"):
    from app.services import batch_service
    return batch_service.create_batch_manual(db, btype, day, None, "系统管理员")


def _rooms(db):
    return db.query(Room).filter(Room.enabled == 1).order_by(Room.room_id).all()


def _setup(db):
    """full_zone：A 已认领未提交(claimed)、B 未认领(unclaimed)、C 已提交(submitted)。"""
    rooms = _rooms(db)
    ra, rb, rc = rooms[0], rooms[1], rooms[2]
    batch = _mk(db, "2026-10-10")
    claim(db, batch.batch_id, [ra.room_id], "李四", "red")
    claim(db, batch.batch_id, [rc.room_id], "王五", "green")
    rec = make_record(db, batch, rc, name="王五", asset_no="2091960001")
    rec.submitted_at = datetime.datetime.now()
    db.commit()
    return batch, ra, rb, rc


def test_reminder_claimed_and_unclaimed_texts(admin_client, db):
    batch, ra, rb, rc = _setup(db)
    r = admin_client.post(f"{PREFIX}/admin/reminders", json={
        "batch_id": batch.batch_id, "room_ids": [ra.room_id, rb.room_id, rc.room_id]})
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    by_room = {it["room_id"]: it for it in data["items"]}

    a = by_room[ra.room_id]
    assert a["room_state"] == "claimed" and a["claimer_name"] == "李四"
    assert a["text"] == f"李四，你好，请尽快完成 {ra.room_name} 房间的设备清点并提交。"

    b = by_room[rb.room_id]
    assert b["room_state"] == "unclaimed" and b["claimer_name"] is None
    assert b["text"] == f"{rb.room_name} 房间尚未认领，请尽快安排认领并完成设备清点与提交。"

    # 已提交进 skipped
    skip = {s["room_id"]: s for s in data["skipped_rooms"]}
    assert rc.room_id in skip and skip[rc.room_id]["reason"] == "already_submitted"

    # merged_text 汇总
    assert data["merged_text"] == (
        f"请尽快完成以下房间的设备清点并提交：{ra.room_name}（李四）、"
        f"{rb.room_name}（未认领）。")


def test_reminder_claimer_names_expand(admin_client, db):
    batch, ra, rb, rc = _setup(db)
    r = admin_client.post(f"{PREFIX}/admin/reminders", json={
        "batch_id": batch.batch_id, "claimer_names": ["李四"]})
    assert r.status_code == 200
    rooms = [it["room_id"] for it in r.json()["data"]["items"]]
    assert rooms == [ra.room_id]


def test_reminder_dedup_union(admin_client, db):
    batch, ra, rb, rc = _setup(db)
    r = admin_client.post(f"{PREFIX}/admin/reminders", json={
        "batch_id": batch.batch_id,
        "room_ids": [ra.room_id, rb.room_id],
        "claimer_names": ["李四"]})  # 重复 A
    data = r.json()["data"]
    rooms = [it["room_id"] for it in data["items"]]
    assert sorted(rooms) == sorted([ra.room_id, rb.room_id])


def test_reminder_empty_targets_4000(admin_client, db):
    batch, ra, rb, rc = _setup(db)
    r = admin_client.post(f"{PREFIX}/admin/reminders", json={"batch_id": batch.batch_id})
    assert r.status_code == 400 and r.json()["code"] == 4000


def test_reminder_batch_not_found_4040(admin_client, db):
    r = admin_client.post(f"{PREFIX}/admin/reminders", json={
        "batch_id": 999999, "room_ids": [1]})
    assert r.status_code == 404 and r.json()["code"] == 4040


def test_reminder_closed_batch_allowed(admin_client, db):
    from app.services import batch_service
    batch, ra, rb, rc = _setup(db)
    batch_service.close_batch(db, batch.batch_id, "刘队长")
    r = admin_client.post(f"{PREFIX}/admin/reminders", json={
        "batch_id": batch.batch_id, "room_ids": [rb.room_id]})
    assert r.status_code == 200
    assert r.json()["data"]["items"][0]["room_state"] == "unclaimed"


def test_reminder_requires_admin(client, db):
    batch, ra, rb, rc = _setup(db)
    r = client.post(f"{PREFIX}/admin/reminders", json={
        "batch_id": batch.batch_id, "room_ids": [rb.room_id]})
    assert r.status_code == 401 and r.json()["code"] == 4010
