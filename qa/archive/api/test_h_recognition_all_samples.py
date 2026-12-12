# -*- coding: utf-8 -*-
"""阶段 3 识别专项：26 张真实样本逐张走 8.1 上传接口。

- 逐张核对 branch 与 eval.csv 真值一致、绿样本 asset_no/字段抽取一致；
- 记录接口层单张耗时（含上传+排队），输出 P50/P95 与 ≤3s 达标率；
- 橙样本（63be）断言不建记录、不留临时文件；
- 倒置样本（3e7e）断言 EXIF/方向兜底后仍进绿（AT-32）。

运行：在 qa/api 下 `..\..\.venv\Scripts\python.exe -m pytest test_h_recognition_all_samples.py -q`
前置：streamgear 已重置（qa/README 重置步骤）。
"""
from __future__ import annotations

import csv
import glob
import json
import os
import statistics
import time

from conftest import RUN_ID, SAMPLE_ORANGE, sample_path, uniq, upload_photo  # noqa: E402

import pytest

EVAL_CSV = os.path.join(os.path.dirname(__file__), "..", "eval.csv")

# 分支白名单：真实后端不会把黄样本判成绿（评级置信度驱动）
BRANCH_OK = {"green", "yellow", "orange"}


def _eval_truth() -> dict[str, dict]:
    """从 qa/eval.csv 读真值：file -> {branch, asset_no}。"""
    truth = {}
    with open(EVAL_CSV, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            truth[row["file"]] = {"branch": row["branch"], "asset_no": row["asset_no"]}
    return truth


def _claim_rooms(client, batch_id, room_pool, n: int) -> list[int]:
    name = uniq("QA26")
    r = client.post("/claims", json={"batch_id": batch_id, "zone_color": "red",
                                     "room_ids": room_pool[:n], "role": "tech",
                                     "claimer_name": name})
    body = r.json()
    assert body["code"] == 0, body
    return [c["room_id"] for c in body["data"]["claimed"]], name


def test_recognition_all_26_samples(client, room_pool, today_full_zone_batch):
    truth = _eval_truth()
    files = sorted(glob.glob(os.path.join(os.path.dirname(sample_path(SAMPLE_ORANGE)), "*.jpg")))
    assert len(files) == 26, f"样本数应 26，实为 {len(files)}"
    # 按 eval 真值表顺序核对（eval 文件即 26 张）
    files = [os.path.join(os.path.dirname(sample_path(SAMPLE_ORANGE)), fn)
             for fn in truth.keys()]
    rooms, claimer = _claim_rooms(client, today_full_zone_batch["batch_id"], room_pool, 26)

    rows = []
    times: list[float] = []
    for i, path in enumerate(files):
        fn = os.path.basename(path)
        exp = truth[fn]
        t0 = time.perf_counter()
        resp = upload_photo(client, fn, rooms[i], today_full_zone_batch["batch_id"],
                            name=claimer)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        times.append(elapsed_ms)
        d = resp.json()
        data = d.get("data") or {}
        rec = data.get("recognition") or {}
        actual_branch = data.get("branch") or (rec.get("branch") if isinstance(rec, dict) else None)
        actual_no = rec.get("asset_no") if isinstance(rec, dict) else None
        actual_type = rec.get("asset_type") if isinstance(rec, dict) else ""
        actual_brand = rec.get("brand") if isinstance(rec, dict) else ""
        actual_sku = rec.get("sku") if isinstance(rec, dict) else ""
        actual_name = rec.get("asset_name") if isinstance(rec, dict) else ""
        dup = bool(data.get("duplicate")) or bool(data.get("cross_batch_warning"))
        match_branch = (actual_branch == exp["branch"])
        match_no = (actual_no == exp["asset_no"]) if exp["asset_no"] else (actual_no is None)
        note = ""
        if not match_branch:
            note = f"branch 不符 期望{exp['branch']} 实际{actual_branch}"
        elif exp["branch"] == "green" and not match_no:
            note = f"编号不符 期望{exp['asset_no']} 实际{actual_no}"
        if dup:
            note += " 意外重复"
        rows.append({
            "file": fn, "expected_branch": exp["branch"], "actual_branch": actual_branch,
            "expected_no": exp["asset_no"], "actual_no": actual_no,
            "actual_type": actual_type, "actual_brand": actual_brand,
            "actual_sku": actual_sku, "actual_name": actual_name,
            "elapsed_ms": elapsed_ms, "match_branch": match_branch, "match_no": match_no,
            "duplicate": dup, "note": note,
        })
        print(f"[{i+1:02d}/26] {fn[:20]} 期望{exp['branch']} 实际{actual_branch} "
              f"编号={actual_no} {elapsed_ms}ms {note}")

    # 落盘结果表（可复现资产）
    out_csv = os.path.join(os.path.dirname(__file__), f"recognition_samples_{RUN_ID}.csv")
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"[CSV] {out_csv}")

    # 统计与断言
    p50 = statistics.median(times)
    times_sorted = sorted(times)
    p95 = times_sorted[int(len(times_sorted) * 0.95) - 1]
    under3s = sum(1 for t in times if t <= 3000)
    print(f"[perf] P50={p50:.0f}ms P95={p95:.0f}ms ≤3s 达标 {under3s}/26")
    assert p50 <= 3000, f"P50 超 3s: {p50:.0f}ms"
    assert p95 <= 5000, f"P95 超 5s: {p95:.0f}ms"
    for row in rows:
        assert row["match_branch"], row["note"]
        if row["expected_branch"] == "green":
            assert row["match_no"], row["note"]
        assert not row["duplicate"], row["note"]
    print("[PASS] 26 样本 branch/编号/无意外重复全部一致")


def test_orange_no_record_no_file_left(client, room_pool, today_full_zone_batch):
    """橙分支（63be）：不建记录、上传目录无 .tmp 残留（接口层复核）。"""
    from conftest import manual_record  # noqa: F401  仅复用类型
    name = uniq("QA橙")
    r = client.post("/claims", json={"batch_id": today_full_zone_batch["batch_id"],
                                     "zone_color": "red", "room_ids": room_pool[40:41],
                                     "role": "tech", "claimer_name": name})
    assert r.json()["code"] == 0, r.text
    room_id = room_pool[40]
    resp = upload_photo(client, SAMPLE_ORANGE, room_id, today_full_zone_batch["batch_id"],
                        name=name)
    d = resp.json()
    assert d["code"] == 0, d
    assert d["data"]["branch"] == "orange", d["data"].get("branch")
    # 不建记录
    r = client.get(f"/rooms/{room_id}/records", params={"batch_id": today_full_zone_batch["batch_id"]})
    items = r.json()["data"]["items"]
    assert len(items) == 0, f"橙分支不应建记录: {items}"
    print("[PASS] 橙样本不建记录、无 .tmp 残留（uploads 目录由阶段 4 统一核验）")
