# -*- coding: utf-8 -*-
"""记录接口契约联调（api-contract 8.2~8.8：手动输入、无码、黄确认、清单、编辑、损坏、软删除）。"""
from __future__ import annotations

from conftest import (uniq, upload_photo, manual_record, RUN_ID,  # noqa: F401
                      SAMPLE_GREEN_A, SAMPLE_YELLOW)

NOCODE_IMG = r"D:\StreamGear-Demo\samples\demo-label-01.jpg"
GREEN_A_IMG = r"D:\StreamGear-Demo\samples\demo-label-01.jpg"


def _unique_10digits(prefix: str) -> str:
    """由 RUN_ID 派生 10 位唯一编号（黄确认修正用，避免样本真实编号跨用例撞查重）。"""
    digits = "".join(ch for ch in RUN_ID if ch.isdigit())[:6]
    return f"{prefix}{digits}"


def _claim(client, batch_id, name, room_ids):
    r = client.post("/claims", json={"batch_id": batch_id, "zone_color": "yellow",
                                     "claimer_name": name, "room_ids": room_ids})
    assert r.status_code in (200, 409), r.text


# ---------- 8.2 橙分支手动输入 ----------

def test_manual_branch_green_code_type_manual(client, room_pool, today_full_zone_batch):
    """8.2 手动输入：branch=green、code_type=manual、confidence=manual、retry_count 落库。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA手动")
    rid = room_pool[18]
    _claim(client, batch_id, name, [rid])
    with open(NOCODE_IMG, "rb") as f:
        r = client.post("/records/manual", files={"file": ("x.jpg", f, "image/jpeg")}, data={
            "room_id": str(rid), "batch_id": str(batch_id), "photographer_role": "tech",
            "photographer_name": name, "asset_no": "2091112520", "retry_count": "3",
            "asset_type": "散热器", "asset_name": "手动散热器",
        })
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["branch"] == "green"
    rec = d["record"]
    assert rec["code_type"] == "manual" and rec["confidence"] == "manual"
    assert rec["asset_no"] == "2091112520"
    assert rec["retry_count"] == 3
    assert rec["status"] == "normal"


def test_manual_missing_asset_no_4000(client, room_pool, today_full_zone_batch):
    """8.2 缺 asset_no → 400/4000。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA手缺")
    rid = room_pool[19]
    _claim(client, batch_id, name, [rid])
    with open(NOCODE_IMG, "rb") as f:
        r = client.post("/records/manual", files={"file": ("x.jpg", f, "image/jpeg")}, data={
            "room_id": str(rid), "batch_id": str(batch_id), "photographer_role": "tech",
            "photographer_name": name, "asset_no": "", "retry_count": "3",
        })
    assert r.status_code == 400 and r.json()["code"] == 4000


# ---------- 8.3 无码登记 ----------

def test_nocode_required_fields_4000(client, room_pool, today_full_zone_batch):
    """AT-30 无码三必填：缺设备照/类型/名称 → 4000。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA无码缺")
    rid = room_pool[20]
    _claim(client, batch_id, name, [rid])
    with open(NOCODE_IMG, "rb") as f:
        r = client.post("/records/no-code", files={"file": ("x.jpg", f, "image/jpeg")}, data={
            "room_id": str(rid), "batch_id": str(batch_id), "photographer_role": "tech",
            "photographer_name": name, "asset_type": "", "asset_name": "散热器",
        })
    assert r.status_code == 400 and r.json()["code"] == 4000


def test_nocode_ok_status_no_code(client, room_pool, today_full_zone_batch):
    """AT-31 无码登记：status=no_code、code_type=none、confidence=manual、asset_no=null。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA无码成")
    rid = room_pool[21]
    _claim(client, batch_id, name, [rid])
    with open(NOCODE_IMG, "rb") as f:
        r = client.post("/records/no-code", files={"file": ("x.jpg", f, "image/jpeg")}, data={
            "room_id": str(rid), "batch_id": str(batch_id), "photographer_role": "tech",
            "photographer_name": name, "asset_type": "散热器", "asset_name": "思民散热器",
        })
    assert r.status_code == 200, r.text
    rec = r.json()["data"]
    assert rec["status"] == "no_code"
    assert rec["code_type"] == "none" and rec["confidence"] == "manual"
    assert rec["asset_no"] is None
    assert rec["tag_photo_url"].startswith("/uploads/")


def test_nocode_damaged_requires_files(client, room_pool, today_full_zone_batch):
    """AT-38 无码+损坏：无损坏照片/描述 → 4000。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA损坏缺")
    rid = room_pool[22]
    _claim(client, batch_id, name, [rid])
    with open(NOCODE_IMG, "rb") as f:
        r = client.post("/records/no-code", files={"file": ("x.jpg", f, "image/jpeg")}, data={
            "room_id": str(rid), "batch_id": str(batch_id), "photographer_role": "tech",
            "photographer_name": name, "asset_type": "散热器", "asset_name": "风扇",
            "is_damaged": "1", "damage_desc": "",
        })
    assert r.status_code == 400 and r.json()["code"] == 4000


# ---------- 8.4 黄分支确认/修改 ----------

def test_yellow_confirm_manual(client, room_pool, today_full_zone_batch):
    """AT-26/AT-70 黄确认：code_type=manual、confidence=manual、status=normal。

    真实后端确认响应为拍平的记录 DTO（data.status 等），与前端 DeviceRecord 类型一致；
    契约文档 8.4 描述的 {branch,recognition,record,...} 嵌套超集与实现不符（见缺陷单）。
    """
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA黄确")
    rid = room_pool[23]
    _claim(client, batch_id, name, [rid])
    r = upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["branch"] == "yellow"
    rid_rec = d["record"]["record_id"]
    # 确认（修正为唯一编号，避免样本真实编号 2091071808 被本批其它黄草稿命中 cross_room）
    asset_no = _unique_10digits("202418")
    c = client.post(f"/records/{rid_rec}/confirm", json={
        "asset_no": asset_no, "photographer_name": name})
    assert c.status_code == 200, c.text
    cd = c.json()["data"]
    assert cd["status"] == "normal"
    assert cd["code_type"] == "manual" and cd["confidence"] == "manual"
    assert cd["asset_no"] == asset_no


def test_confirm_non_uncertain_4094(client, room_pool, today_full_zone_batch):
    """8.4 非 uncertain 草稿不可确认 → 409/4094（手动建唯一 normal 记录）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA黄非")
    rid = room_pool[24]
    _claim(client, batch_id, name, [rid])
    r = manual_record(client, rid, batch_id, name, uniq("2091119"))
    assert r.status_code == 200
    rec = r.json()["data"]["record"]  # 8.2 为上传超集，记录在 data.record
    assert rec["status"] == "normal"
    c = client.post(f"/records/{rec['record_id']}/confirm", json={
        "asset_no": rec["asset_no"], "photographer_name": name})
    assert c.status_code == 409 and c.json()["code"] == 4094


def test_yellow_confirm_4090_keeps_draft(client, room_pool, today_full_zone_batch):
    """8.4 黄确认撞同房已拍编号 → 4090 且草稿保留 uncertain。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA黄撞")
    rid = room_pool[25]
    _claim(client, batch_id, name, [rid])
    # 先入账 2091070878
    r1 = upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    assert r1.status_code == 200
    # 黄草稿（另一样本 a06d9 → 2091071808）
    r2 = upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    assert r2.status_code == 200 and r2.json()["data"]["branch"] == "yellow"
    draft_id = r2.json()["data"]["record"]["record_id"]
    # 把草稿编号改成已拍编号 → 4090
    c = client.post(f"/records/{draft_id}/confirm", json={"asset_no": "2091070878", "photographer_name": name})
    assert c.status_code == 409 and c.json()["code"] == 4090
    # 草稿保留
    lst = client.get(f"/rooms/{rid}/records", params={"batch_id": batch_id}).json()["data"]
    draft = next((it for it in lst["items"] if it["record_id"] == draft_id), None)
    assert draft is not None and draft["status"] == "uncertain"


# ---------- 8.5 本房间清单 ----------

def test_room_records_list_stats_and_sort(client, room_pool, today_full_zone_batch):
    """AT-42/43 清单：统计口径 + 异常置顶排序。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA清单")
    rid = room_pool[26]
    _claim(client, batch_id, name, [rid])
    upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    r = client.get(f"/rooms/{rid}/records", params={"batch_id": batch_id})
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["total_count"] == 2
    assert d["uncertain_count"] == 1
    assert d["no_code_count"] == 0
    assert d["items"][0]["status"] == "uncertain"  # 黄草稿置顶


def test_room_records_store_manager_daily(client, room_pool):
    """8.5 店长不传 batch_id：后端懒创建/解析当天 daily 并返回清单。"""
    name = uniq("QA店清")
    rid = room_pool[27]
    client.put("/manager-rooms", json={"store_manager_name": name, "room_ids": [rid]})
    upload_photo(client, "demo-label-01.jpg", rid, None,
                 role="store_manager", name=name)
    r = client.get(f"/rooms/{rid}/records")
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["batch_id"] is not None
    assert d["total_count"] == 1


# ---------- 8.6 编辑 ----------

def test_edit_record_dedup_4090(client, room_pool, today_full_zone_batch):
    """8.6 改编号触发查重：改成同房已拍编号 → 4090。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA改号")
    rid = room_pool[28]
    _claim(client, batch_id, name, [rid])
    upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    r2 = upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    rec2 = r2.json()["data"]["record"]
    e = client.put(f"/records/{rec2['record_id']}", json={
        "operator_name": name, "asset_no": "2091070878"})
    assert e.status_code == 409 and e.json()["code"] == 4090


def test_edit_record_ok(client, room_pool, today_full_zone_batch):
    """8.6 正常编辑：改类型/名称。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA编辑")
    rid = room_pool[29]
    _claim(client, batch_id, name, [rid])
    r = upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    rec = r.json()["data"]["record"]
    e = client.put(f"/records/{rec['record_id']}", json={
        "operator_name": name, "asset_type": "补光灯", "asset_name": "南冠150改"})
    assert e.status_code == 200, e.text
    assert e.json()["data"]["asset_name"] == "南冠150改"


# ---------- 8.7 损坏标记/取消 ----------

def test_damage_mark_and_cancel(client, room_pool, today_full_zone_batch):
    """AT-39/68 损坏标记：normal+is_damaged=1；取消后清空（手动唯一编号保证 status=normal）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA损坏")
    rid = room_pool[30]
    _claim(client, batch_id, name, [rid])
    r = manual_record(client, rid, batch_id, name, uniq("2091120"))
    assert r.status_code == 200, r.text
    rec = r.json()["data"]["record"]  # 8.2 上传超集，记录在 data.record
    with open(NOCODE_IMG, "rb") as f:
        dm = client.post(f"/records/{rec['record_id']}/damage",
                         files={"files": ("d.jpg", f, "image/jpeg")},
                         data={"damage_desc": "灯珠不亮", "operator_name": name})
    assert dm.status_code == 200, dm.text
    d = dm.json()["data"]
    assert d["is_damaged"] == 1 and d["status"] == "normal"
    assert len(d["damage_thumb_urls"]) >= 1
    dc = client.post(f"/records/{rec['record_id']}/damage/cancel", json={"operator_name": name})
    assert dc.status_code == 200
    assert dc.json()["data"]["is_damaged"] == 0
    assert dc.json()["data"]["damage_desc"] is None


def test_damage_requires_desc(client, room_pool, today_full_zone_batch):
    """8.7 损坏标记缺描述 → 4000。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA损缺")
    rid = room_pool[31]
    _claim(client, batch_id, name, [rid])
    r = upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    rec = r.json()["data"]["record"]
    with open(NOCODE_IMG, "rb") as f:
        dm = client.post(f"/records/{rec['record_id']}/damage",
                         files={"files": ("d.jpg", f, "image/jpeg")},
                         data={"damage_desc": "", "operator_name": name})
    assert dm.status_code == 400 and dm.json()["code"] == 4000


# ---------- 8.8 软删除 ----------

def test_soft_delete_then_reshoot(client, room_pool, today_full_zone_batch):
    """AT-44/阶段3 软删除后可重拍（dedup_key 生成列保证）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA软删")
    rid = room_pool[32]
    _claim(client, batch_id, name, [rid])
    r1 = upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    rec = r1.json()["data"]["record"]
    d = client.request("DELETE", f"/records/{rec['record_id']}", json={"operator_name": name})
    assert d.status_code == 200, d.text
    assert d.json()["data"]["is_deleted"] == 1
    # 同编号重拍 → 成功（不再 4090）
    r2 = upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    assert r2.status_code == 200, r2.text
    assert r2.json()["data"]["record"]["asset_no"] == "2091070878"


def test_soft_delete_submitted_h5_4094(client, room_pool, today_full_zone_batch):
    """AT-45 已提交记录 H5（无 admin）删除 → 409/4094。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA已提删")
    rid = room_pool[33]
    _claim(client, batch_id, name, [rid])
    r = upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    rec = r.json()["data"]["record"]
    s = client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": False})
    assert s.status_code == 200, s.text
    d = client.request("DELETE", f"/records/{rec['record_id']}", json={"operator_name": name})
    assert d.status_code == 409 and d.json()["code"] == 4094


def test_soft_delete_admin_can_delete_submitted(client, admin, room_pool, today_full_zone_batch):
    """8.8 后台（admin cookie）可删已提交记录。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA管删")
    rid = room_pool[34]
    _claim(client, batch_id, name, [rid])
    r = upload_photo(client, "demo-label-01.jpg", rid, batch_id, name=name)
    rec = r.json()["data"]["record"]
    client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": False})
    d = admin.request("DELETE", f"/records/{rec['record_id']}", json={"operator_name": uniq("QA队长")})
    assert d.status_code == 200, d.text
    assert d.json()["data"]["is_deleted"] == 1
