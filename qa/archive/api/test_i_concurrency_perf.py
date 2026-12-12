# -*- coding: utf-8 -*-
"""阶段 4 异常/并发/性能（接口层）：

- 并发认领同一房间 → 恰一成功一 4091（uk_claim_active 兜底）；
- 连续 50 张上传（26 样本×26 房间轮换，串行）→ P50/P95、无 5000 失败堆积、
  记录 18 normal + 7 uncertain（黄草稿入库）；
- 黄样本同房重复上传 → 4090 且复现临时文件泄漏缺陷（DEFECT-STG4-2）；
- 非法文件上传 → 4150、不建记录、不留 .tmp；
- 导出压力：多房间 zip 可解压（含房间类型列）；单房 xlsx 用 openpyxl 打开核对计数；
- 并发上传同编号同房 → 仅一条有效记录（dedup_key 数据层兜底）。
  注意：该用例同时触发 OCR 并发，可能复现 DEFECT-STG4-1（Paddle 引擎并发崩溃，
  另一请求 5000 而非 4090）；无论是否触发，数据层都不得出现双有效记录。

用例顺序刻意安排：并发上传（可能污染 OCR 引擎）放最后。
"""
from __future__ import annotations

import glob
import io
import os
import statistics
import threading
import time
import zipfile

from conftest import (SAMPLE_GREEN_A, SAMPLE_GREEN_BARCODE, SAMPLE_YELLOW,
                      sample_path, uniq, upload_photo)
import openpyxl

ALL_SAMPLES = sorted(glob.glob(os.path.join(os.path.dirname(sample_path(SAMPLE_YELLOW)), "*.jpg")))


def _claim(client, batch_id, room_ids, name, color="red"):
    r = client.post("/claims", json={"batch_id": batch_id, "zone_color": color,
                                     "room_ids": room_ids, "role": "tech", "claimer_name": name})
    assert r.json()["code"] == 0, r.text


def _tmp_left() -> int:
    root = os.path.join(r"D:\StreamGear-Demo\backend", "uploads", ".tmp")
    if not os.path.isdir(root):
        return 0
    return len([f for f in os.listdir(root) if f.endswith(".jpg")])


# ---------------- 并发认领 ----------------

def test_concurrent_claim_same_room(client, today_full_zone_batch, room_pool):
    """并发认领同一房间：uk_claim_active 兜底，恰一成功。"""
    room = room_pool[60]
    batch_id = today_full_zone_batch["batch_id"]
    barrier = threading.Barrier(2)
    results: list[tuple[str, int]] = []

    def do(name: str):
        barrier.wait()
        r = client.post("/claims", json={"batch_id": batch_id, "zone_color": "red",
                                         "room_ids": [room], "role": "tech", "claimer_name": name})
        results.append((name, r.json()["code"]))

    t1 = threading.Thread(target=do, args=(uniq("并发甲"),))
    t2 = threading.Thread(target=do, args=(uniq("并发乙"),))
    t1.start(); t2.start(); t1.join(); t2.join()
    codes = sorted(code for _, code in results)
    assert codes == [0, 4091], f"并发认领结果异常: {results}"
    r = client.get("/rooms/enabled", params={"batch_id": batch_id})
    row = next(x for x in r.json()["data"]["items"] if x["room_id"] == room)
    assert row["claimed_by_name"], "房间未被认领"
    print(f"[PASS] 并发认领：{results} → 恰一成功一 4091（uk_claim_active）")


def _find_uvicorn_procs():
    import psutil
    out = []
    for p in psutil.process_iter(["cmdline"]):
        try:
            cmd = " ".join(p.info["cmdline"] or [])
        except Exception:
            continue
        if "uvicorn" in cmd and "app.main:app" in cmd:
            out.append(p)
    return out


def _sample_server(stop: threading.Event, sink: list, interval: float = 0.5):
    """后台采样 uvicorn 进程 RSS/CPU（用于记录 50 连发期间资源占用）。"""
    import psutil
    procs = _find_uvicorn_procs()
    for p in procs:
        try:
            p.cpu_percent(None)
        except Exception:
            pass
    while not stop.is_set():
        rss = 0
        cpu = 0.0
        for p in procs:
            try:
                rss += p.memory_info().rss
                cpu += p.cpu_percent(None)
            except Exception:
                pass
        sink.append((rss, cpu))
        stop.wait(interval)


# ---------------- 50 张连续上传（串行，模拟真机逐张拍摄） ----------------

def test_50_consecutive_uploads_perf(client, today_full_zone_batch, room_pool):
    """连续 50 次上传：26 样本 × 26 房间轮换，首轮 26 张、次轮 24 张重复。
    断言：无 5000 识别失败；首轮 18 normal + 7 uncertain；重复 4090 不新增；P50/P95。
    另采样服务端内存峰值/CPU（psutil），供报告引用。"""
    rooms = room_pool[62:62 + 26]
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("性能50")
    _claim(client, batch_id, rooms, name)

    sink: list = []
    stop = threading.Event()
    sampler = threading.Thread(target=_sample_server, args=(stop, sink), daemon=True)
    sampler.start()
    t_start = time.perf_counter()
    times: list[float] = []
    code_dist: dict[int, int] = {}
    fail5000 = 0
    try:
        for i in range(50):
            fn = os.path.basename(ALL_SAMPLES[i % len(ALL_SAMPLES)])
            room = rooms[i % len(rooms)]
            t0 = time.perf_counter()
            resp = upload_photo(client, fn, room, batch_id, name=name)
            times.append(round((time.perf_counter() - t0) * 1000, 1))
            d = resp.json()
            code_dist[d.get("code")] = code_dist.get(d.get("code"), 0) + 1
            if d.get("code") == 5000:
                fail5000 += 1
            elif d.get("code") == 0 and isinstance(d.get("data"), dict):
                assert d["data"].get("branch") in ("green", "yellow", "orange"), d
    finally:
        stop.set()
        sampler.join(timeout=3)
    total_s = time.perf_counter() - t_start

    p50 = statistics.median(times)
    srt = sorted(times)
    p95 = srt[int(len(srt) * 0.95) - 1]
    under3s = sum(1 for t in times if t <= 3000)
    if sink:
        rss_peak = max(r for r, _ in sink) / 1024 / 1024
        rss0 = sink[0][0] / 1024 / 1024
        cpu_avg = statistics.mean(c for _, c in sink)
        cpu_peak = max(c for _, c in sink)
    else:
        rss_peak = rss0 = cpu_avg = cpu_peak = -1
    print(f"[perf-50] P50={p50:.0f}ms P95={p95:.0f}ms ≤3s {under3s}/50 总耗时={total_s:.1f}s 分布={code_dist}")
    print(f"[perf-50] 服务端 uvicorn RSS 起{rss0:.0f}MB→峰{rss_peak:.0f}MB；"
          f"CPU 均值{cpu_avg:.0f}% 峰值{cpu_peak:.0f}%（采样{sink.__len__()}点）")
    assert fail5000 == 0, f"出现 {fail5000} 次 5000 识别失败（OCR 并发污染？）"
    assert set(code_dist) <= {0, 4090}, f"出现非预期响应码: {code_dist}"
    assert p50 <= 3000, f"P50 超 3s: {p50:.0f}ms"
    assert p95 <= 6000, f"P95 超 6s: {p95:.0f}ms"

    n_normal = n_uncertain = 0
    for room in rooms:
        r = client.get(f"/rooms/{room}/records", params={"batch_id": batch_id})
        for it in r.json()["data"]["items"]:
            if it["status"] == "normal":
                n_normal += 1
            elif it["status"] == "uncertain":
                n_uncertain += 1
    print(f"[records] 26 房间 normal={n_normal}（预期18）uncertain={n_uncertain}（预期7）")
    assert n_normal == 18, f"normal 记录数异常: {n_normal}"
    assert n_uncertain == 7, f"uncertain 黄草稿数异常: {n_uncertain}"
    print("[PASS] 50 次连续上传：无 5000，18 normal + 7 uncertain，重复不新增")


# ---------------- 黄分支重复（DEFECT-STG4-2 复现） ----------------

def test_yellow_reupload_tmp_leak(client, today_full_zone_batch, room_pool):
    """黄样本同房重复上传：第 2 次 4090 重复拦截；
    但黄分支 _persist_and_finalize 未包 try/except，撞 uk_record_dedup 时临时文件
    不清理（绿/橙分支有清理）——复现 DEFECT-STG4-2：每次泄漏 1 个 .tmp。
    修复后本用例 leak 应变为 0（届时更新断言）。"""
    room = room_pool[88]
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("黄重复")
    _claim(client, batch_id, [room], name)
    u1 = upload_photo(client, SAMPLE_YELLOW, room, batch_id, name=name).json()
    assert u1["code"] == 0 and u1["data"]["branch"] == "yellow", u1
    before = _tmp_left()
    u2 = upload_photo(client, SAMPLE_YELLOW, room, batch_id, name=name).json()
    leak = _tmp_left() - before
    print(f"[yellow] 第2次 code={u2.get('code')} {u2.get('message')}；.tmp 泄漏={leak}")
    assert u2["code"] == 4090, f"黄重复应 4090，实际 {u2.get('code')} {u2.get('message')}"
    # DEFECT-STG4-2 当前行为：泄漏 1 个临时文件（修复后应为 0）
    assert leak == 1, f"缺陷表现变化（预期复现泄漏 1，实际 {leak}），请核对 DEFECT-STG4-2"
    print("[PASS] 复现 DEFECT-STG4-2：黄重复 4090 且 .tmp 泄漏 1 个（待修复）")


# ---------------- 非法文件 ----------------

def test_invalid_file_no_record_no_tmp(client, today_full_zone_batch, room_pool):
    """非法文件（非图片）：4150 错误信封、不建记录、不留 .tmp。"""
    room = room_pool[89]
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("坏文件")
    _claim(client, batch_id, [room], name)
    before = _tmp_left()
    fake = io.BytesIO(b"not-an-image-bytes" * 10)
    r = client.post("/recognition/upload",
                    files={"file": ("fake.jpg", fake, "image/jpeg")},
                    data={"batch_id": str(batch_id), "room_id": str(room),
                          "photographer_role": "tech", "photographer_name": name})
    d = r.json()
    leak = _tmp_left() - before
    print(f"[invalid] 非法文件 code={d.get('code')} {d.get('message')}；.tmp 泄漏={leak}")
    assert d.get("code") == 4150, f"非法文件应 4150，实际 {d.get('code')}"
    rec = client.get(f"/rooms/{room}/records", params={"batch_id": batch_id})
    assert len(rec.json()["data"]["items"]) == 0, "非法文件不应建记录"
    assert leak == 0, f"非法文件泄漏 .tmp {leak} 个"
    print("[PASS] 非法文件：4150、无记录、无 .tmp")


# ---------------- 导出压力 ----------------

def test_export_stress_zip_and_xlsx(client, admin, today_full_zone_batch, room_pool):
    """导出压力：多房间 zip 可解压（含房间类型列）；单房 xlsx 可打开且计数与 API 一致。"""
    rooms = room_pool[90:92]
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("导出压")
    _claim(client, batch_id, rooms, name)
    upload_photo(client, SAMPLE_GREEN_BARCODE, rooms[0], batch_id, name=name)   # 2091070414
    upload_photo(client, SAMPLE_GREEN_A, rooms[1], batch_id, name=name)         # 2091070878

    # 单房 xlsx（这两个样本编号已在 50 连发房间建过，故此处为跨房 duplicate_code，
    # 导出盘点表应照常包含，计数按全部有效记录口径）
    r = admin.get("/admin/exports/stocktake", params={"batch_id": batch_id, "room_ids": str(rooms[0])})
    assert r.status_code == 200, f"单房导出失败 {r.status_code}"
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    ws = wb.active
    header = [c.value for c in ws[1]]
    assert "房间类型" in header, f"表头缺 房间类型: {header}"
    rows_data = ws.max_row - 1
    api = client.get(f"/rooms/{rooms[0]}/records", params={"batch_id": batch_id})
    api_items = api.json()["data"]["items"]
    api_cnt = len(api_items)
    print(f"[export] 单房 xlsx：表头 {len(header)} 列、数据 {rows_data} 行 == API {api_cnt} 条"
          f"（status={[x['status'] for x in api_items]}）")
    assert rows_data == api_cnt, f"xlsx 行数 {rows_data} != API 记录计数 {api_cnt}"

    # 多房间 zip（整层式：多房各一份 xlsx）
    rz = admin.get("/admin/exports/stocktake", params={"batch_id": batch_id,
                                                       "room_ids": f"{rooms[0]},{rooms[1]}"})
    assert rz.status_code == 200
    cd = rz.headers.get("content-disposition", "")
    try:
        zf = zipfile.ZipFile(io.BytesIO(rz.content))
        names = zf.namelist()
        print(f"[export] zip（{cd}）内含 {len(names)} 个文件: {names[:4]}")
        assert sum(1 for n in names if n.endswith(".xlsx")) >= 2, "zip 应含 ≥2 份 xlsx"
        with zf.open(next(n for n in names if n.endswith(".xlsx"))) as xf:
            wb2 = openpyxl.load_workbook(io.BytesIO(xf.read()))
            h2 = [c.value for c in wb2.active[1]]
        assert "房间类型" in h2, f"zip 内 xlsx 表头缺房间类型列: {h2}"
    except zipfile.BadZipFile:
        raise AssertionError(f"多房间导出不是有效 zip（content-type={rz.headers.get('content-type')}）")
    print("[PASS] 导出压力：zip 可解压、xlsx 可打开且计数一致")


# ---------------- 并发上传（放最后：可能触发 OCR 引擎污染） ----------------

def test_concurrent_upload_same_no_single_record(client, today_full_zone_batch, room_pool):
    """并发上传同编号同房：dedup_key 数据层兜底，库中仅一条有效记录。
    响应层：理想为 [green, 4090]；若并发打挂 Paddle 引擎（DEFECT-STG4-1），
    第二个请求可能是 5000——两种情况都不允许出现双有效记录。"""
    room = room_pool[61]
    batch_id = today_full_zone_batch["batch_id"]
    name = uniq("并发拍")
    _claim(client, batch_id, [room], name)
    barrier = threading.Barrier(2)
    results: list[dict] = []

    def do():
        barrier.wait()
        resp = upload_photo(client, SAMPLE_GREEN_A, room, batch_id, name=name)
        results.append(resp.json())

    t1 = threading.Thread(target=do)
    t2 = threading.Thread(target=do)
    t1.start(); t2.start(); t1.join(); t2.join()
    codes = sorted(d.get("code") for d in results)
    print(f"[concurrent-upload] 响应码 {codes}：{[d.get('message') for d in results]}")
    greens = [d for d in results
              if isinstance(d.get("data"), dict) and d["data"].get("branch") == "green"]
    assert len(greens) == 1, f"并发上传应恰一成功: {results}"

    r = client.get(f"/rooms/{room}/records", params={"batch_id": batch_id})
    items = [x for x in r.json()["data"]["items"] if x["asset_no"] == "2091070878"]
    assert len(items) == 1, f"并发上传产生 {len(items)} 条记录（dedup 数据层失效）"
    if codes == [0, 5000]:
        print("[DEFECT-STG4-1] 并发上传触发 OCR 引擎崩溃（5000）；数据层仍仅 1 条有效记录")
    else:
        assert codes == [0, 4090], f"非预期并发结果: {codes}"
        print("[PASS] 并发上传：[green, 4090]，库中仅 1 条（dedup_key）")
