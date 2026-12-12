# -*- coding: utf-8 -*-
"""提交状态推导、force 逻辑、快照回写、空房间拦截（api-contract 9.1~9.3）。"""
import pytest

from app.core.response import BusinessError
from app.db.models.room import Room
from app.schemas.submit import SubmitBody
from app.services import batch_service, claim_service, submit_service
from app.repositories import record_repo
from app.schemas.claim import ClaimSubmitBody
from tests.conftest import seed_rooms, make_record

pytestmark = pytest.mark.usefixtures("db")


def _setup(db, claimer="张三", room_no="7101"):
    batch = batch_service.create_full_zone_today(db, "刘队长")
    rooms = seed_rooms(db)
    rid = rooms[room_no]
    room = db.get(Room, rid)
    claim_service.submit_claims(db, ClaimSubmitBody(
        batch_id=batch.batch_id,
        claimer_name=claimer, room_ids=[rid]))
    return batch, room


def _submit_body(batch, name="张三", force=False):
    return SubmitBody(batch_id=batch.batch_id, photographer_role="tech",
                      photographer_name=name, force=force)


def test_empty_room_submit_4000(db):
    batch, room = _setup(db)
    with pytest.raises(BusinessError) as ei:
        submit_service.submit_room(db, room.room_id, _submit_body(batch))
    assert ei.value.code == 4000


def test_pending_counts(db):
    batch, room = _setup(db)
    make_record(db, batch, room, status="normal")
    make_record(db, batch, room, status="uncertain",
                asset_no="20240?", code_type="ocr", confidence="medium")
    d = submit_service.pending(db, room.room_id, batch.batch_id, "张三")
    assert d["total_count"] == 2
    assert d["uncertain_count"] == 1
    assert d["can_commit_without_force"] is False


def test_submit_with_uncertain_no_force_4001(db):
    batch, room = _setup(db)
    make_record(db, batch, room, status="normal")
    make_record(db, batch, room, status="uncertain",
                asset_no="20240?", code_type="ocr", confidence="medium")
    with pytest.raises(BusinessError) as ei:
        submit_service.submit_room(db, room.room_id, _submit_body(batch, force=False))
    assert ei.value.code == 4001
    assert ei.value.data["uncertain_count"] == 1
    # 未提交
    recs = record_repo.list_room_records(db, batch.batch_id, room.room_id)
    assert all(r.submitted_at is None for r in recs)


def test_force_submit_sets_recheck(db):
    batch, room = _setup(db)
    make_record(db, batch, room, status="normal")
    u = make_record(db, batch, room, status="uncertain",
                    asset_no="20240?", code_type="ocr", confidence="medium")
    r = submit_service.submit_room(db, room.room_id, _submit_body(batch, force=True))
    assert r["recheck_count"] == 1
    db.refresh(u)
    assert u.need_recheck == 1
    assert u.status == "uncertain"  # 状态不变，仅打待补录标记
    assert u.submitted_at is not None


def test_submit_writes_snapshot_and_submitted_at(db):
    batch, room = _setup(db)
    rec = make_record(db, batch, room, status="normal", asset_no="2091000010")
    r = submit_service.submit_room(db, room.room_id, _submit_body(batch))
    assert r["submitted_at"] is not None
    db.refresh(rec)
    assert rec.submitted_at is not None
    assert rec.room_name_snapshot == "7101"


def test_submit_returns_message(db):
    batch, room = _setup(db)
    make_record(db, batch, room, status="normal")
    r = submit_service.submit_room(db, room.room_id, _submit_body(batch))
    assert r["message"]["text"] == "7101 直播间设备 / 无异常"


def test_submit_permission_4030(db):
    batch, room = _setup(db, claimer="张三")
    make_record(db, batch, room, status="normal")
    with pytest.raises(BusinessError) as ei:
        submit_service.submit_room(db, room.room_id, _submit_body(batch, name="李四"))
    assert ei.value.code == 4030


def test_submit_closed_4230(db):
    batch, room = _setup(db)
    make_record(db, batch, room, status="normal")
    batch_service.close_batch(db, batch.batch_id, "刘队长")
    with pytest.raises(BusinessError) as ei:
        submit_service.submit_room(db, room.room_id, _submit_body(batch))
    assert ei.value.code == 4230


def test_preview_does_not_write_state(db):
    from app.schemas.submit import PreviewBody

    batch, room = _setup(db)
    make_record(db, batch, room, status="normal")
    body = PreviewBody(batch_id=batch.batch_id, room_ids=[room.room_id],
                       photographer_role="tech", photographer_name="张三")
    r = submit_service.preview(db, body)
    assert len(r["items"]) == 1
    assert r["items"][0]["text"] == "7101 直播间设备 / 无异常"
    recs = record_repo.list_room_records(db, batch.batch_id, room.room_id)
    assert all(x.submitted_at is None for x in recs)
