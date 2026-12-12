# -*- coding: utf-8 -*-
"""提交与群消息接口契约联调（api-contract 第 9 章：9.1~9.5）。"""
from __future__ import annotations

import itertools

from conftest import (uniq, upload_photo, manual_record,  # noqa: F401
                      SAMPLE_GREEN_A, SAMPLE_YELLOW)

NOCODE_IMG = r"D:\StreamGear-Demo\samples\demo-label-01.jpg"


def _claim(client, batch_id, name, room_ids):
    r = client.post("/claims", json={"batch_id": batch_id, "zone_color": "green",
                                     "claimer_name": name, "room_ids": room_ids})
    assert r.status_code in (200, 409), r.text


_green_counter = itertools.count(1)


def _room_with_1_green(client, room_pool, batch_id, name, idx):
    """建一个只有 1 条绿记录（唯一编号，status=normal）的认领房间，返回 room_id。"""
    rid = room_pool[idx]
    _claim(client, batch_id, name, [rid])
    no = f"202413{900 + next(_green_counter)}"  # 10 位唯一编号，避免共享样本跨房间撞查重
    r = manual_record(client, rid, batch_id, name, no)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["record"]["status"] == "normal"
    return rid


# ---------- 9.1 pending ----------

def test_pending_clean_room(client, room_pool, today_full_zone_batch):
    """9.1 无未处理项：can_commit_without_force=true。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA待清")
    rid = _room_with_1_green(client, room_pool, batch_id, name, 35)
    r = client.get(f"/rooms/{rid}/pending", params={"batch_id": batch_id, "operator_name": name})
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["uncertain_count"] == 0
    assert d["total_count"] == 1
    assert d["can_commit_without_force"] is True


def test_pending_with_uncertain(client, room_pool, today_full_zone_batch):
    """9.1 有黄草稿：uncertain_count=1、can_commit_without_force=false。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA待黄")
    rid = room_pool[36]
    _claim(client, batch_id, name, [rid])
    r = upload_photo(client, SAMPLE_YELLOW, rid, batch_id, name=name)
    assert r.status_code == 200 and r.json()["data"]["branch"] == "yellow"
    p = client.get(f"/rooms/{rid}/pending", params={"batch_id": batch_id, "operator_name": name})
    d = p.json()["data"]
    assert d["uncertain_count"] == 1
    assert d["can_commit_without_force"] is False


# ---------- 9.2 预览 ----------

def test_preview_multi_room_no_write(client, room_pool, today_full_zone_batch):
    """9.2 预览：多房间逐间一条、纯生成不改状态。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA预览")
    rid1 = _room_with_1_green(client, room_pool, batch_id, name, 37)
    rid2 = room_pool[38]
    _claim(client, batch_id, name, [rid2])
    upload_photo(client, SAMPLE_GREEN_A, rid2, batch_id, name=name)
    r = client.post("/submit/preview", json={
        "batch_id": batch_id, "room_ids": [rid1, rid2],
        "photographer_role": "tech", "photographer_name": name})
    assert r.status_code == 200, r.text
    items = r.json()["data"]["items"]
    assert len(items) == 2, "多房间应逐间一条"
    for it in items:
        assert set(it.keys()) == {"room_id", "room_name", "room_type", "text", "stats"}
        assert it["stats"]["total"] == 1
    lst = client.get(f"/rooms/{rid1}/records", params={"batch_id": batch_id}).json()["data"]
    assert lst["submitted_at"] is None  # 预览不写态


def test_preview_empty_room_no_anomaly(client, room_pool, today_full_zone_batch):
    """9.2 N=0 房间预览：文本含"无异常"（不拦截，纯生成）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA空览")
    rid = room_pool[39]
    _claim(client, batch_id, name, [rid])
    r = client.post("/submit/preview", json={
        "batch_id": batch_id, "room_ids": [rid],
        "photographer_role": "tech", "photographer_name": name})
    assert r.status_code == 200
    item = r.json()["data"]["items"][0]
    assert "无异常" in item["text"]
    assert item["stats"]["total"] == 0


# ---------- 9.3 提交 ----------

def test_submit_clean_room_snapshot(client, room_pool, today_full_zone_batch):
    """AT-62/9.3 提交：回写 submitted_at 与 room_name_snapshot（唯一编号 → 消息无异常）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA提交")
    rid = room_pool[40]
    _claim(client, batch_id, name, [rid])
    r = manual_record(client, rid, batch_id, name, uniq("2091121"))
    assert r.status_code == 200, r.text
    s = client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": False})
    assert s.status_code == 200, s.text
    d = s.json()["data"]
    assert d["submitted_at"]
    assert d["recheck_count"] == 0
    assert "无异常" in d["message"]["text"]
    lst = client.get(f"/rooms/{rid}/records", params={"batch_id": batch_id}).json()["data"]
    assert lst["submitted_at"] is not None
    rec = lst["items"][0]
    assert rec["room_name_snapshot"] == rec["room_name"]


def test_submit_uncertain_4001_force(client, room_pool, today_full_zone_batch):
    """AT-55 未处理项：force=false → 4001；force=true → need_recheck=1。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA强提")
    rid = room_pool[41]
    _claim(client, batch_id, name, [rid])
    r = upload_photo(client, SAMPLE_YELLOW, rid, batch_id, name=name)
    draft_id = r.json()["data"]["record"]["record_id"]
    s1 = client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": False})
    assert s1.status_code == 400 and s1.json()["code"] == 4001
    # 契约 9.3：data.uncertain_count / no_code_incomplete_count（非 "uncertain" 键）
    assert s1.json()["data"].get("uncertain_count") == 1
    assert s1.json()["data"].get("no_code_incomplete_count") == 0
    s2 = client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": True})
    assert s2.status_code == 200, s2.text
    assert s2.json()["data"]["recheck_count"] == 1
    lst = client.get(f"/rooms/{rid}/records", params={"batch_id": batch_id}).json()["data"]
    draft = next(it for it in lst["items"] if it["record_id"] == draft_id)
    assert draft["need_recheck"] == 1
    assert draft["status"] == "uncertain"  # 状态保持


def test_submit_empty_room_4000(client, room_pool, today_full_zone_batch):
    """9.3 空房间提交 → 400/4000（空房间不清点）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA空提")
    rid = room_pool[42]
    _claim(client, batch_id, name, [rid])
    s = client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": False})
    assert s.status_code == 400 and s.json()["code"] == 4000


def test_submit_wrong_person_4030(client, room_pool, today_full_zone_batch):
    """9.3 非认领人提交 → 403/4030。"""
    batch_id = today_full_zone_batch["batch_id"]
    owner = uniq("QA主")
    rid = _room_with_1_green(client, room_pool, batch_id, owner, 43)
    s = client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": uniq("QA外人"), "force": False})
    assert s.status_code == 403 and s.json()["code"] == 4030


def test_submit_store_manager_own_room(client, room_pool):
    """9.3 店长提交：须为 owner_store_manager；daily 批次懒创建后提交成功。

    注：契约 9.3 要求 batch_id 必填，真实后端与 mock 的差异见缺陷单 P1——
    前端 RoomInventory.vue:822 店长提交不传 batch_id（mock 自动解析 daily），
    真实后端返回 4000 batch_id Field required，店长 H5 提交在真实后端必失败。
    此处按契约传 daily batch_id 验证其余提交链路；缺省行为另行断言固定缺陷。
    """
    name = uniq("QA店提")
    rid = room_pool[44]
    client.put("/manager-rooms", json={"store_manager_name": name, "room_ids": [rid]})
    upload_photo(client, SAMPLE_GREEN_A, rid, None, role="store_manager", name=name)
    # 缺省不传 batch_id：固定真实后端当前行为（契约要求必填，前端未传 → 前端缺陷）
    s_missing = client.post(f"/rooms/{rid}/submit", json={
        "photographer_role": "store_manager", "photographer_name": name, "force": False})
    assert s_missing.status_code == 400 and s_missing.json()["code"] == 4000, s_missing.text
    # 显式传 daily batch_id：店长提交成功（daily 由上传时懒创建）
    daily = client.get("/batches/current", params={"batch_type": "daily"}).json()["data"]
    assert daily is not None and daily["batch_type"] == "daily"
    s = client.post(f"/rooms/{rid}/submit", json={
        "batch_id": daily["batch_id"], "photographer_role": "store_manager",
        "photographer_name": name, "force": False})
    assert s.status_code == 200, s.text
    d = s.json()["data"]
    assert "自查" in d["message"]["text"]  # 店长文案


# ---------- 9.4 飞书发送 ----------

def test_feishu_send_unconfigured(client, room_pool):
    """AT-53 未配置 Webhook：始终 200、逐条 success=false（不真实外发）。"""
    r = client.post("/feishu/send", json={
        "photographer_role": "tech",
        "items": [{"room_id": room_pool[3], "text": "7208 直播间设备 / 无异常"}],
    })
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert "results" in d
    item = d["results"][0]
    assert item["success"] is False
    assert "Webhook" in (item["error"] or "") or "webhook" in (item["error"] or "").lower()


# ---------- 9.5 提交后再改 ----------

def test_submit_then_modify_then_resubmit(client, room_pool, today_full_zone_batch):
    """AT-54/9.5 提交后当天本人可改、可再提交（刷新 submitted_at）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA再提")
    rid = _room_with_1_green(client, room_pool, batch_id, name, 45)
    s1 = client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": False})
    assert s1.status_code == 200
    t1 = s1.json()["data"]["submitted_at"]
    lst = client.get(f"/rooms/{rid}/records", params={"batch_id": batch_id}).json()["data"]
    rec = lst["items"][0]
    e = client.put(f"/records/{rec['record_id']}", json={
        "operator_name": name, "asset_name": rec["asset_name"] + "改"})
    assert e.status_code == 200, e.text
    s2 = client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": False})
    assert s2.status_code == 200
    t2 = s2.json()["data"]["submitted_at"]
    assert t2 >= t1
