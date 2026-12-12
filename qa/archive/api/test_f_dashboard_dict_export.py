# -*- coding: utf-8 -*-
"""看板 / 字典 / 导出 / 口令接口契约联调（api-contract 第 10/11/12/13 章）。"""
from __future__ import annotations

import zipfile
import io

import openpyxl

from conftest import (uniq, upload_photo,  # noqa: F401
                      SAMPLE_GREEN_A, SAMPLE_YELLOW)

NOCODE_IMG = r"D:\StreamGear-Demo\samples\demo-label-01.jpg"


def _claim(client, batch_id, name, room_ids):
    r = client.post("/claims", json={"batch_id": batch_id, "zone_color": "green",
                                     "claimer_name": name, "room_ids": room_ids})
    assert r.status_code in (200, 409), r.text


# ---------- 13.1 口令 ----------

def test_admin_login_wrong_password(client):
    """AT-57 错误口令 → 401/4011。"""
    r = client.post("/admin/auth/login", json={"password": "wrong-pass-xyz"})
    assert r.status_code == 401 and r.json()["code"] == 4011


def test_admin_unauthorized_no_cookie(client):
    """无 admin cookie 访问 admin 接口 → 401/4010。"""
    r = client.get("/admin/dashboard")
    assert r.status_code == 401 and r.json()["code"] == 4010


def test_admin_login_logout(admin):
    """13.1/13.2 登录成功 + 登出清除 cookie。"""
    r = admin.post("/admin/auth/logout")
    assert r.status_code == 200
    set_cookie = r.headers.get("set-cookie", "")
    assert "Max-Age=0" in set_cookie or "admin_token=;" in set_cookie


# ---------- 10.1 看板 ----------

def test_dashboard_full_zone_states(client, admin, room_pool, today_full_zone_batch):
    """AT-58/10.1 full_zone 看板：unclaimed→claimed→submitted 状态推导。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA看板")
    rid_unclaimed, rid_claimed, rid_submitted = room_pool[46], room_pool[47], room_pool[48]
    _claim(client, batch_id, name, [rid_claimed, rid_submitted])
    upload_photo(client, SAMPLE_GREEN_A, rid_claimed, batch_id, name=name)
    upload_photo(client, "demo-label-01.jpg", rid_submitted, batch_id, name=name)
    client.post(f"/rooms/{rid_submitted}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": False})
    d = admin.get("/admin/dashboard", params={"batch_id": batch_id}).json()["data"]
    rows = {it["room_id"]: it for it in d["rows"]}
    assert rows[rid_unclaimed]["room_state"] == "unclaimed"
    assert rows[rid_claimed]["room_state"] == "claimed"
    assert rows[rid_submitted]["room_state"] == "submitted"
    assert rows[rid_claimed]["device_count"] == 1
    assert d["totals"]["rooms"] >= 84


def test_dashboard_submitted_recheck(client, admin, room_pool, today_full_zone_batch):
    """10.1 force 提交 → submitted_recheck。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA复核")
    rid = room_pool[49]
    _claim(client, batch_id, name, [rid])
    r = upload_photo(client, SAMPLE_YELLOW, rid, batch_id, name=name)
    assert r.json()["data"]["branch"] == "yellow"
    client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": True})
    d = admin.get("/admin/dashboard", params={"batch_id": batch_id}).json()["data"]
    row = next(it for it in d["rows"] if it["room_id"] == rid)
    assert row["room_state"] == "submitted_recheck"
    assert row["recheck_count"] == 1


def test_dashboard_daily_states(client, admin, room_pool):
    """10.1 daily 看板：按房间聚合四态（店长自查）。

    注：真实后端 9.3 提交要求 batch_id 必填（契约如此），店长需显式传 daily
    batch_id；前端 H5 店长提交不传（mock 才懒解析），缺陷见缺陷单 P1。
    """
    name = uniq("QA日看")
    rid_sub, rid_claimed = room_pool[50], room_pool[51]
    client.put("/manager-rooms", json={"store_manager_name": name, "room_ids": [rid_sub, rid_claimed]})
    upload_photo(client, SAMPLE_GREEN_A, rid_sub, None, role="store_manager", name=name)
    upload_photo(client, "demo-label-01.jpg", rid_claimed, None,
                 role="store_manager", name=name)
    daily = client.get("/batches/current", params={"batch_type": "daily"}).json()["data"]
    assert daily is not None
    client.post(f"/rooms/{rid_sub}/submit", json={
        "batch_id": daily["batch_id"], "photographer_role": "store_manager",
        "photographer_name": name, "force": False})
    d = admin.get("/admin/dashboard", params={"batch_id": daily["batch_id"]}).json()["data"]
    assert d["batch_type"] == "daily"
    rows = {it["room_id"]: it for it in d["rows"]}
    assert rows[rid_sub]["room_state"] == "submitted"
    assert rows[rid_claimed]["room_state"] == "claimed"


# ---------- 10.2/10.3 待补录与总览 ----------

def test_recheck_and_overview(client, admin, room_pool, today_full_zone_batch):
    """10.2 待补录筛选 + 10.3 记录总览分页。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA补录")
    rid = room_pool[52]
    _claim(client, batch_id, name, [rid])
    r = upload_photo(client, SAMPLE_YELLOW, rid, batch_id, name=name)
    rec = r.json()["data"]["record"]
    client.post(f"/rooms/{rid}/submit", json={
        "batch_id": batch_id, "photographer_role": "tech",
        "photographer_name": name, "force": True})
    rc = admin.get("/admin/records/recheck", params={"batch_id": batch_id}).json()["data"]
    assert any(it["record_id"] == rec["record_id"] for it in rc["items"])
    ov = admin.get("/admin/records", params={"batch_id": batch_id, "page": 1, "page_size": 20}).json()["data"]
    assert set(ov.keys()) == {"page", "page_size", "total", "items"}


# ---------- 11.x 字典 ----------

def test_asset_type_search_and_create(client):
    """11.1/11.2 字典：预置可搜、手填新增幂等。"""
    r = client.get("/asset-types", params={"keyword": "采集卡", "enabled_only": 1})
    assert r.status_code == 200
    items = r.json()["data"]["items"]
    assert any(it["type_name"] == "采集卡" and it["source"] == "preset" for it in items)
    tn = uniq("QA矩阵")
    c1 = client.post("/asset-types", json={"type_name": tn, "created_by_name": uniq("QA赵")})
    c2 = client.post("/asset-types", json={"type_name": tn, "created_by_name": uniq("QA钱")})
    assert c1.status_code == 200 and c2.status_code == 200
    assert c1.json()["data"]["dict_id"] == c2.json()["data"]["dict_id"]
    s = client.get("/asset-types", params={"keyword": tn, "enabled_only": 1})
    assert any(it["type_name"] == tn for it in s.json()["data"]["items"])


def test_asset_type_disable_merge(client, admin):
    """11.3/11.4 停用 + 合并。"""
    src = client.post("/asset-types", json={"type_name": uniq("QA停用"), "created_by_name": "QA"})
    src_id = src.json()["data"]["dict_id"]
    tgt = client.post("/asset-types", json={"type_name": uniq("QA目标"), "created_by_name": "QA"})
    tgt_id = tgt.json()["data"]["dict_id"]
    ds = admin.post(f"/admin/asset-types/{src_id}/disable")
    assert ds.status_code == 200
    assert ds.json()["data"]["enabled"] == 0
    mg = admin.post("/admin/asset-types/merge", json={
        "source_ids": [src_id], "target_id": tgt_id, "operator_name": uniq("QA队长")})
    assert mg.status_code == 200, mg.text
    s = client.get("/asset-types", params={"keyword": "QA停用", "enabled_only": 0})
    item = next(it for it in s.json()["data"]["items"] if it["dict_id"] == src_id)
    assert item["enabled"] == 0
    assert item["merged_to_dict_id"] == tgt_id
    s1 = client.get("/asset-types", params={"keyword": "QA停用", "enabled_only": 1})
    assert all(it["dict_id"] != src_id for it in s1.json()["data"]["items"])


def test_asset_names_completion(client):
    """11.5 资产名称自动补全。"""
    r = client.get("/asset-names", params={"asset_type": "补光灯", "keyword": "南冠", "limit": 10})
    assert r.status_code == 200
    assert isinstance(r.json()["data"]["items"], list)


# ---------- 12.x 导出 ----------

def _prepare_export_data(client, room_pool, batch_id, name, base):
    """构造：1 条有码绿 + 1 条无码损坏 + 1 条有码损坏 + 1 条黄草稿（pool[base..base+3]）。"""
    rid_g = room_pool[base]
    rid_n = room_pool[base + 1]
    rid_d = room_pool[base + 2]
    rid_y = room_pool[base + 3]
    _claim(client, batch_id, name, [rid_g, rid_n, rid_d, rid_y])
    upload_photo(client, "demo-label-01.jpg", rid_g, batch_id, name=name)
    with open(NOCODE_IMG, "rb") as f:
        client.post("/records/no-code", files={"file": ("n.jpg", f, "image/jpeg")}, data={
            "room_id": str(rid_n), "batch_id": str(batch_id), "photographer_role": "tech",
            "photographer_name": name, "asset_type": "散热器", "asset_name": "导出散热器",
            "is_damaged": "1", "damage_desc": "风扇不转"})
    r = upload_photo(client, "demo-label-01.jpg", rid_d, batch_id, name=name)
    rec = r.json()["data"]["record"]
    with open(NOCODE_IMG, "rb") as f:
        client.post(f"/records/{rec['record_id']}/damage", files={"files": ("d.jpg", f, "image/jpeg")},
                    data={"damage_desc": "屏幕裂", "operator_name": name})
    upload_photo(client, SAMPLE_YELLOW, rid_y, batch_id, name=name)
    return rid_g, rid_n, rid_d, rid_y


def test_export_stocktake_single_xlsx(client, admin, room_pool, today_full_zone_batch):
    """12.1 单房盘点表：xlsx 下载、文件名、内容列。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA导出")
    rid_g, *_ = _prepare_export_data(client, room_pool, batch_id, name, 53)
    r = admin.get("/admin/exports/stocktake", params={"batch_id": batch_id, "room_ids": str(rid_g)})
    assert r.status_code == 200, r.text[:200]
    ct = r.headers.get("content-type", "")
    assert "spreadsheetml" in ct
    cd = r.headers.get("content-disposition", "")
    assert ".xlsx" in cd and "attachment" in cd
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    header = [str(c) if c is not None else "" for c in rows[0]]
    assert "房间名称" in header and "房间类型" in header and "资产编号" in header
    # 12.1 导出用人类可读的房间类型显示名（live_room → "直播间"），非枚举原值
    assert any(row[1] == "直播间" for row in rows[1:]), f"房间类型列应为显示名: {rows[1:]}"


def test_export_stocktake_multi_zip(client, admin, room_pool, today_full_zone_batch):
    """12.1 多房间 → zip（每房一份 xlsx）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA导z")
    rid_g, rid_n, *_ = _prepare_export_data(client, room_pool, batch_id, name, 57)
    r = admin.get("/admin/exports/stocktake", params={"batch_id": batch_id,
                                                      "room_ids": f"{rid_g},{rid_n}"})
    assert r.status_code == 200
    assert "zip" in r.headers.get("content-type", "") or "octet-stream" in r.headers.get("content-type", "")
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    names = zf.namelist()
    assert len(names) >= 1
    assert any("_盘点表.xlsx" in n for n in names)


def test_export_nocode_duplicate_damage(client, admin, room_pool, today_full_zone_batch):
    """12.2/12.3/12.4 三类异常清单：下载成功 + 损坏清单内嵌缩略图。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA异导")
    _prepare_export_data(client, room_pool, batch_id, name, 61)
    # 构造跨房间重复：同编号 2091070878 在另一房间
    rid_x = room_pool[65]
    _claim(client, batch_id, name, [rid_x])
    upload_photo(client, "demo-label-01.jpg", rid_x, batch_id, name=name)
    # 12.2 无码
    r1 = admin.get("/admin/exports/no-code", params={"batch_id": batch_id})
    assert r1.status_code == 200 and "xlsx" in r1.headers.get("content-disposition", "")
    wb1 = openpyxl.load_workbook(io.BytesIO(r1.content))
    rows1 = list(wb1.active.iter_rows(values_only=True))
    assert any("散热器" in str(row) for row in rows1), "无码清单缺少无码记录"
    # 12.3 重复编码
    r2 = admin.get("/admin/exports/duplicate", params={"batch_id": batch_id})
    assert r2.status_code == 200 and "xlsx" in r2.headers.get("content-disposition", "")
    wb2 = openpyxl.load_workbook(io.BytesIO(r2.content))
    rows2 = list(wb2.active.iter_rows(values_only=True))
    assert any("2091070878" in str(row) for row in rows2), "重复清单缺少编号 2091070878"
    # 12.4 损坏（含内嵌图片）
    r3 = admin.get("/admin/exports/damage", params={"batch_id": batch_id})
    assert r3.status_code == 200 and "xlsx" in r3.headers.get("content-disposition", "")
    wb3 = openpyxl.load_workbook(io.BytesIO(r3.content))
    ws3 = wb3.active
    assert len(ws3._images) >= 1, "损坏清单未内嵌缩略图"
    rows3 = list(wb3.active.iter_rows(values_only=True))
    header3 = [str(c) if c is not None else "" for c in rows3[0]]
    assert "房间类型" in header3, "损坏清单缺房间类型列"


def test_export_requires_admin(client):
    """12.x 无 admin cookie → 4010（注意：共享 client 未被登录污染）。"""
    r = client.get("/admin/exports/stocktake", params={"batch_id": 1})
    assert r.status_code == 401 and r.json()["code"] == 4010
