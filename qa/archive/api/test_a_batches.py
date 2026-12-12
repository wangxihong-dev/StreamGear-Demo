# -*- coding: utf-8 -*-
"""批次接口契约联调（api-contract 第 4 章：4.1/4.2/4.3/4.4）。"""
from __future__ import annotations

from conftest import uniq, RUN_ID


def test_batch_envelope_shape(client, today_full_zone_batch):
    """4.1 当前批次：统一信封 + 批次 DTO 字段齐全。"""
    r = client.get("/batches/current", params={"batch_type": "full_zone"})
    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == {"code", "message", "data"}
    assert body["code"] == 0
    b = body["data"]
    assert b is not None
    assert b["batch_id"] == today_full_zone_batch["batch_id"]
    for k in ("batch_id", "batch_type", "batch_name", "batch_date", "status",
              "created_by_name", "closed_by_name", "created_at", "closed_at"):
        assert k in b, f"批次 DTO 缺字段 {k}"
    assert b["batch_type"] == "full_zone"
    assert b["status"] == "open"


def test_batch_current_daily_null_or_shape(client):
    """4.1 daily 批次：无店长记录时应为 null（干净库）；有则为 daily 批次对象。"""
    r = client.get("/batches/current", params={"batch_type": "daily"})
    assert r.status_code == 200
    data = r.json()["data"]
    if data is not None:
        assert data["batch_type"] == "daily"
        for k in ("batch_id", "batch_name", "batch_date", "status"):
            assert k in data


def test_batch_create_idempotent(client):
    """4.2 一键创建幂等：重复调用返回同一批次、不报错。"""
    created_by = uniq("QA幂等")
    r1 = client.post("/batches/full-zone/today", json={"created_by_name": created_by})
    r2 = client.post("/batches/full-zone/today", json={"created_by_name": created_by})
    assert r1.status_code == 200 and r2.status_code == 200
    b1, b2 = r1.json()["data"], r2.json()["data"]
    assert b1["batch_id"] == b2["batch_id"]
    assert b1["batch_date"] == b2["batch_date"]


def test_batch_list_pagination(client, today_full_zone_batch):
    """4.4 历史批次列表：分页结构 + 按 batch_date 倒序。"""
    r = client.get("/batches", params={"batch_type": "full_zone", "page": 1, "page_size": 5})
    assert r.status_code == 200
    body = r.json()
    data = body["data"]
    assert set(data.keys()) == {"page", "page_size", "total", "items"}
    assert data["page"] == 1
    assert data["page_size"] == 5
    assert data["total"] >= 1
    assert isinstance(data["items"], list)
    # 倒序校验（若 ≥2 个批次）
    dates = [it["batch_date"] for it in data["items"]]
    assert dates == sorted(dates, reverse=True), "批次列表未按 batch_date 倒序"


def test_batch_list_page_size_cap(client):
    """分页 page_size 上限 100（契约 1.4）：超限 → 400/4000（校验拒绝而非静默裁剪）。"""
    r = client.get("/batches", params={"page": 1, "page_size": 999})
    assert r.status_code == 400 and r.json()["code"] == 4000
    # 上限 100 本身可用
    r2 = client.get("/batches", params={"page": 1, "page_size": 100})
    assert r2.status_code == 200 and r2.json()["data"]["page_size"] == 100


def test_batch_missing_type_defaults_fullzone(client):
    """4.1 不传 batch_type 默认 full_zone。"""
    r = client.get("/batches/current")
    assert r.status_code == 200
    data = r.json()["data"]
    if data is not None:
        assert data["batch_type"] == "full_zone"
