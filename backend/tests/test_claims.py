# -*- coding: utf-8 -*-
"""认领提交/追加/冲突/改派（api-contract 6.1~6.3）。"""
import pytest

from app.core.response import BusinessError
from app.db.models.room import Room
from app.schemas.claim import ClaimSubmitBody, ReassignBody
from app.services import batch_service, claim_service
from app.repositories import claim_repo
from tests.conftest import seed_rooms, claim

pytestmark = pytest.mark.usefixtures("db")


def _body(batch_id, name, room_ids, _legacy_color=None):
    return ClaimSubmitBody(batch_id=batch_id,
                           claimer_name=name, room_ids=room_ids)


def test_claim_ok(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    ids = [rooms["7101"], rooms["7102"]]
    r = claim_service.submit_claims(db, _body(batch.batch_id, "张三", ids))
    assert len(r["claimed"]) == 2
    assert r["conflicts"] == []


def test_claim_self_idempotent(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    rid = rooms["7101"]
    claim_service.submit_claims(db, _body(batch.batch_id, "张三", [rid]))
    r = claim_service.submit_claims(db, _body(batch.batch_id, "张三", [rid]))
    assert r["claimed"] == []
    assert r["conflicts"] == []
    # 仍只有一条 active
    active = claim_repo.list_active_by_claimer(db, batch.batch_id, "张三")
    assert len(active) == 1


def test_claim_partial_conflict(db):
    """一个房间已被他人占、另一个空闲：部分成功，不整体回滚。"""
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    r1, r2 = rooms["7101"], rooms["7102"]
    claim_service.submit_claims(db, _body(batch.batch_id, "张三", [r1]))
    r = claim_service.submit_claims(db, _body(batch.batch_id, "李四", [r1, r2], "red"))
    assert len(r["claimed"]) == 1
    assert r["claimed"][0]["room_id"] == r2
    assert len(r["conflicts"]) == 1
    assert r["conflicts"][0]["room_id"] == r1
    assert r["conflicts"][0]["claimer_name"] == "张三"


def test_claim_all_conflict_4091(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    r1, r2 = rooms["7101"], rooms["7102"]
    claim_service.submit_claims(db, _body(batch.batch_id, "张三", [r1, r2]))
    with pytest.raises(BusinessError) as ei:
        claim_service.submit_claims(db, _body(batch.batch_id, "王五", [r1, r2], "blue"))
    assert ei.value.code == 4091


def test_claim_duplicate_room_ids_4000(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    rid = rooms["7101"]
    with pytest.raises(BusinessError) as ei:
        claim_service.submit_claims(db, _body(batch.batch_id, "张三", [rid, rid]))
    assert ei.value.code == 4000


def test_claim_closed_batch_4230(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    rid = rooms["7101"]
    batch_service.close_batch(db, batch.batch_id, "刘队长")
    with pytest.raises(BusinessError) as ei:
        claim_service.submit_claims(db, _body(batch.batch_id, "张三", [rid]))
    assert ei.value.code == 4230


def test_reassign_transaction(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    rid = rooms["7101"]
    claim_service.submit_claims(db, _body(batch.batch_id, "张三", [rid]))
    body = ReassignBody(batch_id=batch.batch_id, room_id=rid,
                        new_claimer_name="王五", operator_name="刘队长")
    new = claim_service.reassign(db, body)
    assert new["claimer_name"] == "王五"
    assert new["status"] == "active"
    # 旧行 reassigned，新行 active
    active = claim_repo.get_active(db, batch.batch_id, rid)
    assert active.claimer_name == "王五"
    mine_old = claim_service.my_rooms(db, batch.batch_id, "张三")["items"]
    assert all(x["room_id"] != rid for x in mine_old)
    mine_new = claim_service.my_rooms(db, batch.batch_id, "王五")["items"]
    assert any(x["room_id"] == rid for x in mine_new)


def test_reassign_without_active_4040(db):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    rid = rooms["7103"]
    body = ReassignBody(batch_id=batch.batch_id, room_id=rid,
                        new_claimer_name="王五", operator_name="刘队长")
    with pytest.raises(BusinessError) as ei:
        claim_service.reassign(db, body)
    assert ei.value.code == 4040
