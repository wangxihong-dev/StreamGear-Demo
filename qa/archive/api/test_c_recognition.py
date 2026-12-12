# -*- coding: utf-8 -*-
"""识别上传与三级查重接口契约联调（api-contract 8.1，含 6.2 应用层查重顺序）。

依赖 conftest 的样本真值；本模块同时是阶段 3 识别专项的接口侧基础覆盖。
房间使用 room_pool 索引（每用例不同房间，避免相互干扰）。
"""
from __future__ import annotations

from conftest import (uniq, upload_photo, manual_record,  # noqa: F401
                      SAMPLE_GREEN_BARCODE, SAMPLE_GREEN_QRCODE, SAMPLE_GREEN_A,
                      SAMPLE_GREEN_INVERTED, SAMPLE_YELLOW, SAMPLE_ORANGE)


# ---------- 8.1 上传识别分支 ----------

def _claim(client, batch_id, name, room_ids):
    r = client.post("/claims", json={"batch_id": batch_id, "zone_color": "green",
                                     "claimer_name": name, "room_ids": room_ids})
    assert r.status_code in (200, 409), r.text


def test_green_barcode_branch(client, room_pool, today_full_zone_batch):
    """绿分支：条码直出，自动入账 normal，字段带出正确。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA绿条")
    _claim(client, batch_id, name, [room_pool[3]])
    r = upload_photo(client, SAMPLE_GREEN_BARCODE, room_pool[3], batch_id, name=name)
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["branch"] == "green"
    rec = d["record"]
    assert rec["status"] == "normal"
    assert rec["asset_no"] == "2091070414"
    assert rec["code_type"] == "barcode" and rec["confidence"] == "high"
    assert rec["tag_photo_url"].startswith("/uploads/")
    assert d["duplicate"] is None
    assert d["cross_batch_warning"] is False


def test_green_qrcode_branch(client, room_pool, today_full_zone_batch):
    """绿分支：二维码直出。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA绿码")
    _claim(client, batch_id, name, [room_pool[4]])
    r = upload_photo(client, SAMPLE_GREEN_QRCODE, room_pool[4], batch_id, name=name)
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["branch"] == "green"
    assert d["record"]["code_type"] == "qrcode"


def test_green_ocr_field_extract(client, room_pool, today_full_zone_batch):
    """绿分支：A 型 OCR 字段（类型/品牌/SKU/名称）自动带出。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA绿OCR")
    _claim(client, batch_id, name, [room_pool[5]])
    r = upload_photo(client, SAMPLE_GREEN_A, room_pool[5], batch_id, name=name)
    assert r.status_code == 200, r.text
    rec = r.json()["data"]["record"]
    assert rec["asset_no"] == "2091070878"
    assert rec["asset_type"] == "补光灯"
    assert rec["brand"] == "南冠"
    assert rec["ocr_raw_text"]  # 溯源文本非空


def test_green_inverted_180(client, room_pool, today_full_zone_batch):
    """AT-32 倒置 180° 样本：方向校正后进绿。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA倒置")
    _claim(client, batch_id, name, [room_pool[6]])
    r = upload_photo(client, SAMPLE_GREEN_INVERTED, room_pool[6], batch_id, name=name)
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["branch"] == "green"
    assert d["record"]["asset_no"] == "2091070664"


def test_yellow_branch_draft(client, room_pool, today_full_zone_batch):
    """黄分支：建 uncertain 草稿，疑似编号 + suspect_positions。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA黄稿")
    _claim(client, batch_id, name, [room_pool[7]])
    r = upload_photo(client, SAMPLE_YELLOW, room_pool[7], batch_id, name=name)
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["branch"] == "yellow"
    rec = d["record"]
    assert rec["status"] == "uncertain"
    assert rec["code_type"] == "ocr" and rec["confidence"] == "medium"
    recog = d["recognition"]
    assert recog["asset_no"]  # 疑似编号非空
    assert isinstance(recog["suspect_positions"], list)


def test_orange_branch_no_record_no_file(client, room_pool, today_full_zone_batch):
    """橙分支：不建记录、返回 branch=orange。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA橙")
    _claim(client, batch_id, name, [room_pool[8]])
    r = upload_photo(client, SAMPLE_ORANGE, room_pool[8], batch_id, name=name)
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["branch"] == "orange"
    assert d["record"] is None
    assert d["recognition"]["asset_no"] == ""


def test_upload_unclaimed_room_4030(client, room_pool, today_full_zone_batch):
    """AT-14 未认领房间拍照 → 403/4030。"""
    r = upload_photo(client, SAMPLE_GREEN_BARCODE, room_pool[9], today_full_zone_batch["batch_id"],
                     name=uniq("QA路人"))
    assert r.status_code == 403 and r.json()["code"] == 4030


def test_upload_wrong_claimer_4030(client, room_pool, today_full_zone_batch):
    """8.1 认领人不是拍照人 → 4030。"""
    owner = uniq("QA主人")
    batch_id = today_full_zone_batch["batch_id"]
    client.post("/claims", json={"batch_id": batch_id, "zone_color": "red",
                                 "claimer_name": owner, "room_ids": [room_pool[10]]})
    r = upload_photo(client, SAMPLE_GREEN_BARCODE, room_pool[10], batch_id, name=uniq("QA外人"))
    assert r.status_code == 403 and r.json()["code"] == 4030


# ---------- 三级查重 ----------

def test_same_room_4090_hardblock(client, room_pool, today_full_zone_batch):
    """AT-33 同房间重复：409/4090，响应含已拍记录四要素，不产生新记录。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA重拍")
    _claim(client, batch_id, name, [room_pool[11]])
    r1 = upload_photo(client, SAMPLE_GREEN_A, room_pool[11], batch_id, name=name)
    assert r1.status_code == 200
    rid = r1.json()["data"]["record"]["record_id"]
    r2 = upload_photo(client, SAMPLE_GREEN_A, room_pool[11], batch_id, name=name)
    assert r2.status_code == 409
    body = r2.json()
    assert body["code"] == 4090
    existing = body["data"]["existing"]
    for k in ("record_id", "asset_no", "tag_thumb_url", "photographer_name", "shot_at", "status"):
        assert k in existing, f"4090 缺 {k}"
    assert existing["record_id"] == rid
    # 清单仍只有 1 条
    lst = client.get(f"/rooms/{room_pool[11]}/records", params={"batch_id": batch_id}).json()["data"]
    assert lst["total_count"] == 1


def test_same_room_trim_hit(client, room_pool, today_full_zone_batch):
    """AT-36/AT-73 编号首尾/全角空格 trim 后仍命中 4090。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA空格")
    _claim(client, batch_id, name, [room_pool[12]])
    upload_photo(client, SAMPLE_GREEN_A, room_pool[12], batch_id, name=name)
    # 手动输入带空格编号
    with open(r"D:\StreamGear-Demo\samples\demo-label-01.jpg", "rb") as f:
        r = client.post("/records/manual", files={"file": ("x.jpg", f, "image/jpeg")}, data={
            "room_id": str(room_pool[12]), "batch_id": str(batch_id),
            "photographer_role": "tech", "photographer_name": name,
            "asset_no": "  2091070878\u3000", "retry_count": "3",
        })
    assert r.status_code == 409 and r.json()["code"] == 4090


def test_cross_room_duplicate_code(client, room_pool, today_full_zone_batch):
    """AT-34 同批次跨房间同编号 → duplicate_code + 双方进重复编码清单。

    用唯一编号（manual 建记录）避免与其它用例的真实样本资产号互相污染。
    """
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA跨房")
    rid_a, rid_b = room_pool[13], room_pool[14]
    for rid in (rid_a, rid_b):
        client.post("/claims", json={"batch_id": batch_id, "zone_color": "green",
                                     "claimer_name": name, "room_ids": [rid]})
    asset_no = "2091119001"
    r1 = manual_record(client, rid_a, batch_id, name, asset_no)
    assert r1.status_code == 200, r1.text
    r2 = manual_record(client, rid_b, batch_id, name, asset_no)
    assert r2.status_code == 200, r2.text
    # 8.2 manual 响应为上传超集：data.{branch,recognition,record,duplicate,...}
    d = r2.json()["data"]
    assert d["record"]["status"] == "duplicate_code"
    assert d["duplicate"]["level"] == "cross_room"
    assert d["duplicate"]["ref_room_id"] == rid_a
    assert d["duplicate"]["ref_thumb_url"]


def test_cross_batch_warning(client, room_pool, today_full_zone_batch):
    """AT-35/AT-71 跨批次同编号：仅提示、正常入账、不产生 duplicate_code。

    构造：① 技术员在今天 full_zone 房间 A 拍编号 X（入 full_zone 批次）；
    ② 店长在房间 B（owner=店长）拍同编号 X（懒创建 daily 批次，不同 batch_id）
       → 应返回 cross_batch_warning=true、record.status=normal、无 duplicate。
    """
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA跨批")
    rid_a, rid_b = room_pool[15], room_pool[16]
    client.post("/claims", json={"batch_id": batch_id, "zone_color": "blue",
                                 "claimer_name": name, "room_ids": [rid_a]})
    client.put("/manager-rooms", json={"store_manager_name": name, "room_ids": [rid_b]})
    # ① full_zone 先拍
    r1 = upload_photo(client, SAMPLE_GREEN_A, rid_a, batch_id, name=name)
    assert r1.status_code == 200, r1.text
    # ② 店长 daily 拍同编号
    r2 = upload_photo(client, SAMPLE_GREEN_A, rid_b, None, role="store_manager", name=name)
    assert r2.status_code == 200, r2.text
    d = r2.json()["data"]
    assert d["cross_batch_warning"] is True, d
    assert d["record"]["status"] == "normal"
    assert d["record"]["duplicate_ref_room"] is None
    assert d["duplicate"]["level"] == "cross_batch"


def test_no_code_never_conflicts(client, room_pool, today_full_zone_batch):
    """AT-37 无码设备重复登记不触发编号查重。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA无码")
    rid = room_pool[17]
    client.post("/claims", json={"batch_id": batch_id, "zone_color": "yellow",
                                 "claimer_name": name, "room_ids": [rid]})
    payload = {"room_id": str(rid), "batch_id": str(batch_id), "photographer_role": "tech",
               "photographer_name": name, "asset_type": "散热器", "asset_name": "测试散热器"}
    with open(r"D:\StreamGear-Demo\samples\demo-label-01.jpg", "rb") as f:
        r1 = client.post("/records/no-code", files={"file": ("a.jpg", f, "image/jpeg")}, data=payload)
        r2 = client.post("/records/no-code", files={"file": ("b.jpg", f, "image/jpeg")}, data=payload)
    assert r1.status_code == 200 and r2.status_code == 200, (r1.text, r2.text)
    assert r2.json()["data"]["status"] == "no_code"
