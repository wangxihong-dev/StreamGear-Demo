# -*- coding: utf-8 -*-
"""房间 / 认领 / 店长房间接口契约联调（api-contract 第 5/6/7 章）。"""
from __future__ import annotations

from conftest import uniq  # noqa: F401
# 注意：只导入非 fixture 辅助项；fixture（client/admin/room_pool/a_room 等）由参数名解析，
# 禁止 `from conftest import client` 等（会破坏 session 缓存，见 conftest 注释）。


# ---------- 5.x 房间 ----------

def test_rooms_enabled_tech_view(client, a_room, today_full_zone_batch):
    """5.1 技术人员勾选页：字段齐全、新房间未认领。"""
    batch_id = today_full_zone_batch["batch_id"]
    r = client.get("/rooms/enabled", params={"batch_id": batch_id})
    assert r.status_code == 200
    items = r.json()["data"]["items"]
    target = next((it for it in items if it["room_id"] == a_room["room_id"]), None)
    assert target is not None, "新房间未出现在启用列表"
    for k in ("room_id", "room_name", "room_no", "room_type", "floor",
              "claimed_by_name", "claimed_by_me", "zone_color", "owner_is_me"):
        assert k in target, f"5.1 项缺字段 {k}"
    assert target["claimed_by_name"] is None
    assert target["claimed_by_me"] is False
    assert target["owner_is_me"] is False


def test_rooms_enabled_only_enabled(client, a_room, admin):
    """5.1 只返回 enabled=1 的房间（停用后不再出现）。"""
    admin.post(f"/admin/rooms/{a_room['room_id']}/enabled", json={"enabled": 0})
    try:
        r = client.get("/rooms/enabled", params={"batch_id": 1})
        items = r.json()["data"]["items"]
        assert all(it["room_id"] != a_room["room_id"] for it in items), "停用房间仍出现在 H5 列表"
    finally:
        admin.post(f"/admin/rooms/{a_room['room_id']}/enabled", json={"enabled": 1})


def test_rooms_admin_list_filters(admin, a_room):
    """5.2 后台房间列表：类型/楼层/启用/关键字筛选 + has_records。"""
    rid = a_room["room_id"]
    r = admin.get("/admin/rooms", params={"room_type": "live_room", "floor": 99, "enabled": 1,
                                          "keyword": a_room["room_name"], "page": 1, "page_size": 20})
    assert r.status_code == 200
    data = r.json()["data"]
    assert set(data.keys()) == {"page", "page_size", "total", "items"}
    assert data["total"] >= 1
    item = next((it for it in data["items"] if it["room_id"] == rid), None)
    assert item is not None
    assert item["has_records"] is False
    assert item["room_type"] == "live_room" and item["enabled"] == 1


def test_room_create_dup_name_4092(admin, a_room):
    """5.4 重名新增 → 409/4092。"""
    r = admin.post("/admin/rooms", json={
        "room_name": a_room["room_name"], "room_no": "x", "room_type": "live_room",
        "floor": 1, "owner_store_manager": None, "remark": None,
    })
    assert r.status_code == 409
    assert r.json()["code"] == 4092
    assert "已存在" in r.json()["message"]


def test_room_create_missing_required_4000(admin):
    """5.4 缺 room_name/room_type → 400/4000。"""
    r = admin.post("/admin/rooms", json={"room_name": "", "room_type": "live_room", "floor": 1})
    assert r.status_code == 400 and r.json()["code"] == 4000
    r2 = admin.post("/admin/rooms", json={"room_name": uniq("QA缺类型"), "room_type": "", "floor": 1})
    assert r2.status_code == 400 and r2.json()["code"] == 4000


def test_room_update_rename(admin, a_room):
    """5.5 编辑房间：全量更新 + 改名生效。"""
    new_name = a_room["room_name"] + "改"
    r = admin.put(f"/admin/rooms/{a_room['room_id']}", json={
        "room_name": new_name, "room_no": new_name, "room_type": "live_room",
        "floor": 99, "owner_store_manager": None, "remark": "改过",
    })
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["room_name"] == new_name and data["remark"] == "改过"
    # 改回原名（还原，供其他用例依赖）
    admin.put(f"/admin/rooms/{a_room['room_id']}", json={
        "room_name": a_room["room_name"], "room_no": a_room["room_name"], "room_type": "live_room",
        "floor": 99, "owner_store_manager": None, "remark": "qa-fixture",
    })


def test_room_batch_disable(admin):
    """5.6 批量停用跳号。"""
    names = [uniq(f"QA批停{i}") for i in range(3)]
    ids = []
    for n in names:
        r = admin.post("/admin/rooms", json={"room_name": n, "room_no": None, "room_type": "other",
                                             "floor": None, "owner_store_manager": None, "remark": None})
        ids.append(r.json()["data"]["room_id"])
    r = admin.post("/admin/rooms/batch-disable", json={"room_ids": ids})
    assert r.status_code == 200, r.text
    for rid in ids:
        d = admin.get(f"/admin/rooms/{rid}").json()["data"]
        assert d["enabled"] == 0


def test_room_delete_has_records_4093(client, admin, today_full_zone_batch, a_room):
    """5.7 有认领历史即禁删 → 409/4093（认领后未删记录也应 4093）。"""
    # 先做一次认领（产生认领历史）
    name = uniq("QA禁删")
    r = client.post("/claims", json={
        "batch_id": today_full_zone_batch["batch_id"], "zone_color": "red",
        "claimer_name": name, "room_ids": [a_room["room_id"]],
    })
    assert r.status_code in (200, 409), r.text
    r2 = admin.delete(f"/admin/rooms/{a_room['room_id']}")
    assert r2.status_code == 409 and r2.json()["code"] == 4093


def test_room_delete_never_used(admin):
    """5.7 从未使用房间可物理删除。"""
    r = admin.post("/admin/rooms", json={"room_name": uniq("QA可删"), "room_no": None,
                                         "room_type": "other", "floor": None,
                                         "owner_store_manager": None, "remark": None})
    rid = r.json()["data"]["room_id"]
    d = admin.delete(f"/admin/rooms/{rid}")
    assert d.status_code == 200, d.text
    # 再查详情应 404
    g = admin.get(f"/admin/rooms/{rid}")
    assert g.status_code == 404 and g.json()["code"] == 4040


def test_room_detail_404(admin):
    r = admin.get("/admin/rooms/999999999")
    assert r.status_code == 404 and r.json()["code"] == 4040


# ---------- 6.x 认领 ----------

def test_claim_ok_and_append(client, today_full_zone_batch, a_room, room_pool):
    """6.1 认领成功 + 追加认领（多颜色多房间）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA认领")
    r1 = client.post("/claims", json={"batch_id": batch_id, "zone_color": "yellow",
                                      "claimer_name": name, "room_ids": [a_room["room_id"]]})
    assert r1.status_code == 200, r1.text
    d1 = r1.json()["data"]
    assert d1["claimed"] and not d1["conflicts"]
    assert d1["claimed"][0]["room_id"] == a_room["room_id"]

    # 追加认领第二个房间（room_pool 保证真实存在）
    r2 = client.post("/claims", json={"batch_id": batch_id, "zone_color": "blue",
                                      "claimer_name": name, "room_ids": [room_pool[0]]})
    assert r2.status_code == 200, r2.text
    assert len(r2.json()["data"]["claimed"]) == 1


def test_claim_partial_conflict(client, today_full_zone_batch, a_room, room_pool):
    """6.1 部分冲突：已认领房间进 conflicts，其余成功。"""
    batch_id = today_full_zone_batch["batch_id"]
    name_a = uniq("QA甲")
    client.post("/claims", json={"batch_id": batch_id, "zone_color": "green",
                                 "claimer_name": name_a, "room_ids": [a_room["room_id"]]})
    name_b = uniq("QA乙")
    r = client.post("/claims", json={"batch_id": batch_id, "zone_color": "green",
                                     "claimer_name": name_b,
                                     "room_ids": [a_room["room_id"], room_pool[1]]})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert any(c["room_id"] == a_room["room_id"] and c["claimer_name"] == name_a for c in d["conflicts"])
    assert len(d["claimed"]) == 1


def test_claim_all_conflict_4091(client, today_full_zone_batch, a_room):
    """6.1 全冲突 → 409/4091。"""
    batch_id = today_full_zone_batch["batch_id"]
    name_a = uniq("QA丙")
    client.post("/claims", json={"batch_id": batch_id, "zone_color": "red",
                                 "claimer_name": name_a, "room_ids": [a_room["room_id"]]})
    r = client.post("/claims", json={"batch_id": batch_id, "zone_color": "red",
                                     "claimer_name": uniq("QA丁"), "room_ids": [a_room["room_id"]]})
    assert r.status_code == 409 and r.json()["code"] == 4091


def test_claim_self_idempotent(client, today_full_zone_batch, a_room):
    """6.1 本人重复认领同一房间 → 幂等跳过（视为成功）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA本人")
    body = {"batch_id": batch_id, "zone_color": "yellow", "claimer_name": name,
            "room_ids": [a_room["room_id"]]}
    r1 = client.post("/claims", json=body)
    r2 = client.post("/claims", json=body)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r2.json()["data"]["claimed"] or not r2.json()["data"]["conflicts"]


def test_claim_mine_counts(client, today_full_zone_batch, a_room):
    """6.2 我的房间：字段与计数（未拍 0 条）。"""
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("QA我的")
    client.post("/claims", json={"batch_id": batch_id, "zone_color": "yellow",
                                 "claimer_name": name, "room_ids": [a_room["room_id"]]})
    r = client.get("/claims/mine", params={"batch_id": batch_id, "claimer_name": name})
    assert r.status_code == 200
    items = r.json()["data"]["items"]
    target = next((it for it in items if it["room_id"] == a_room["room_id"]), None)
    assert target is not None
    assert target["room_state"] == "claimed"
    assert target["total_count"] == 0
    assert target["status"] == "active"


def test_reassign(client, admin, today_full_zone_batch, a_room):
    """6.3 改派：旧行 reassigned + 新行 active，记录/拍照人保留。"""
    batch_id = today_full_zone_batch["batch_id"]
    old = uniq("QA旧")
    new = uniq("QA新")
    client.post("/claims", json={"batch_id": batch_id, "zone_color": "blue",
                                 "claimer_name": old, "room_ids": [a_room["room_id"]]})
    r = admin.post("/admin/claims/reassign", json={
        "batch_id": batch_id, "room_id": a_room["room_id"],
        "new_claimer_name": new, "operator_name": uniq("QA队长"), "zone_color": "blue",
    })
    assert r.status_code == 200, r.text
    new_claim = r.json()["data"]
    assert new_claim["claimer_name"] == new and new_claim["status"] == "active"
    # 我的房间：旧人不再有，新人拥有
    mine_old = client.get("/claims/mine", params={"batch_id": batch_id, "claimer_name": old}).json()["data"]["items"]
    mine_new = client.get("/claims/mine", params={"batch_id": batch_id, "claimer_name": new}).json()["data"]["items"]
    assert all(it["room_id"] != a_room["room_id"] for it in mine_old)
    assert any(it["room_id"] == a_room["room_id"] for it in mine_new)


# ---------- 7.x 店长房间 ----------

def test_manager_rooms_save_overwrite(client, a_room, room_pool):
    """7.2 保存店长负责房间：覆盖提示 overwritten。"""
    mgr1, mgr2 = uniq("QA店长一"), uniq("QA店长二")
    rid_b = room_pool[2]
    # mgr2 先占 rid_b
    r = client.put("/manager-rooms", json={"store_manager_name": mgr2, "room_ids": [rid_b]})
    assert r.status_code == 200, r.text
    # mgr1 全量覆盖 a_room 与 rid_b
    r2 = client.put("/manager-rooms", json={"store_manager_name": mgr1,
                                            "room_ids": [a_room["room_id"], rid_b]})
    assert r2.status_code == 200, r2.text
    d = r2.json()["data"]
    # 后端按 room_id 升序返回 saved_room_ids（非请求顺序）
    assert sorted(d["saved_room_ids"]) == sorted([a_room["room_id"], rid_b])
    assert any(o["room_id"] == rid_b and o["from_name"] == mgr2 for o in d["overwritten"]), \
        f"缺少覆盖提示: {d}"
    # 7.1 查询 mgr1 负责房间
    q = client.get("/manager-rooms", params={"store_manager_name": mgr1})
    ids = [it["room_id"] for it in q.json()["data"]["items"]]
    assert a_room["room_id"] in ids and rid_b in ids
    # mgr2 的房间被置空
    q2 = client.get("/manager-rooms", params={"store_manager_name": mgr2})
    assert all(it["room_id"] != rid_b for it in q2.json()["data"]["items"])


def test_manager_rooms_owner_view(client, a_room):
    """5.1 店长视图：owner_is_me 标记。"""
    mgr = uniq("QA店长查")
    client.put("/manager-rooms", json={"store_manager_name": mgr, "room_ids": [a_room["room_id"]]})
    r = client.get("/rooms/enabled", params={"owner_name": mgr})
    items = r.json()["data"]["items"]
    target = next((it for it in items if it["room_id"] == a_room["room_id"]), None)
    assert target is not None and target["owner_is_me"] is True
