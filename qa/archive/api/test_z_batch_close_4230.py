# -*- coding: utf-8 -*-
"""批次结束后的全局只读（api-contract 4.3 + 8.1 业务校验；PRD AT-08）。

注意：本模块会结束当天 full_zone 批次，文件名 test_z_* 保证在全部联调用例之后执行；
跑完后如需继续联调，请按 qa/README 重置 streamgear 库。
"""
from __future__ import annotations

from conftest import uniq, upload_photo  # noqa: F401

NOCODE_IMG = r"D:\StreamGear-Demo\samples\demo-label-01.jpg"


def test_close_batch_idempotent(client, admin, today_full_zone_batch):
    """4.3 结束批次：成功；重复结束幂等返回原批次。"""
    bid = today_full_zone_batch["batch_id"]
    closer = uniq("QA队长")
    r1 = admin.post(f"/admin/batches/{bid}/close", json={"closed_by_name": closer})
    assert r1.status_code == 200, r1.text
    b = r1.json()["data"]
    assert b["status"] == "closed"
    assert b["closed_by_name"] == closer
    r2 = admin.post(f"/admin/batches/{bid}/close", json={"closed_by_name": closer})
    assert r2.status_code == 200
    assert r2.json()["data"]["batch_id"] == bid


def test_write_ops_blocked_4230(client, admin, room_pool, today_full_zone_batch):
    """AT-08 结束后写操作 → 423/4230（认领/上传/提交）。"""
    bid = today_full_zone_batch["batch_id"]
    rid = room_pool[56]
    r = client.post("/claims", json={"batch_id": bid, "zone_color": "red",
                                     "claimer_name": uniq("QA后到"), "room_ids": [rid]})
    assert r.status_code == 423 and r.json()["code"] == 4230
    r2 = upload_photo(client, "demo-label-01.jpg", rid, bid)
    assert r2.status_code == 423 and r2.json()["code"] == 4230
    with open(NOCODE_IMG, "rb") as f:
        r3 = client.post("/records/manual", files={"file": ("x.jpg", f, "image/jpeg")}, data={
            "room_id": str(rid), "batch_id": str(bid),
            "photographer_role": "tech", "photographer_name": uniq("QA"),
            "asset_no": "2091112599", "retry_count": "3"})
    assert r3.status_code == 423 and r3.json()["code"] == 4230
    r4 = client.post(f"/rooms/{rid}/submit", json={
        "batch_id": bid, "photographer_role": "tech",
        "photographer_name": uniq("QA"), "force": False})
    assert r4.status_code == 423 and r4.json()["code"] == 4230
    r5 = client.get("/batches", params={"batch_type": "full_zone", "page": 1, "page_size": 5})
    assert r5.status_code == 200  # 历史仍可读
