# -*- coding: utf-8 -*-
"""DEFECT-STG4-1 复现脚本：OCR_CONCURRENCY=2 时并发识别打挂 Paddle 推理引擎。

运行前提（重要）：
1. 后端以 OCR_CONCURRENCY=2（默认值）启动：
   $env:OCR_CONCURRENCY="2"; uvicorn app.main:app --port 8000
2. streamgear 库已重置（python qa/reset_db.py）；
3. 在 backend 目录、用 .venv 解释器运行：
   ..\..\.venv\Scripts\python.exe qa\api\repro_ocr_concurrency_c2.py

现象：
- 两个上传请求屏障并发（同时进入 OCR 车道）→ 其中一个可能 green、另一个可能 5000/4090；
- 之后串行 30 张本应全部成功，却出现大量 code=5000（predictor.run RuntimeError:
  Unknown exception），引擎被污染，重启后端进程才恢复。
- 对照：OCR_CONCURRENCY=1 启动时，并发请求被信号量串行化，50 连发 0 次 5000。

结论：Paddle Inference predictor 在同进程多车道并发 run 下不稳定，
建议生产将 OCR_CONCURRENCY 设为 1（或改为独立推理进程/服务）。
"""
from __future__ import annotations

import glob
import os
import sys
import threading
import time

import httpx

BASE = "http://127.0.0.1:8000/api/v1"
SAMPLES = r"D:\StreamGear-Demo\samples"


def main() -> int:
    admin = httpx.Client(base_url=BASE, timeout=120)
    login = admin.post("/admin/auth/login", json={"password": "admin"})
    assert login.status_code == 200, f"登录失败：{login.text}（口令见 .env）"
    client = httpx.Client(base_url=BASE, timeout=120)

    b = client.post("/batches/full-zone/today", json={"created_by_name": "并发污染探针"})
    batch_id = b.json()["data"]["batch_id"]
    rid = str(int(time.time()))[-6:]

    def make_room(tag):
        rr = admin.post("/admin/rooms", json={"room_name": f"QA并发-{tag}-{rid}",
                                              "room_no": f"QA并发-{tag}-{rid}",
                                              "room_type": "live_room", "floor": 99})
        return rr.json()["data"]["room_id"]

    rooms = [make_room(i) for i in range(31)]
    client.post("/claims", json={"batch_id": batch_id, "zone_color": "red",
                                 "room_ids": rooms, "role": "tech",
                                 "claimer_name": "并发探针"})
    files = sorted(os.path.basename(x) for x in glob.glob(os.path.join(SAMPLES, "*.jpg")))
    green_a = next(f for f in files if f.startswith("demo-label"))

    def upload(fn, room):
        with open(os.path.join(SAMPLES, fn), "rb") as f:
            return client.post("/recognition/upload",
                               files={"file": (fn, f, "image/jpeg")},
                               data={"batch_id": str(batch_id), "room_id": str(room),
                                     "photographer_role": "tech",
                                     "photographer_name": "并发探针"}).json()

    # 1) 屏障并发：同一编号、同一房间（也同时命中 dedup 竞态）
    barrier = threading.Barrier(2)
    out = []

    def fire():
        barrier.wait()
        out.append(upload(green_a, rooms[0]))

    t1 = threading.Thread(target=fire)
    t2 = threading.Thread(target=fire)
    t1.start(); t2.start(); t1.join(); t2.join()
    print("并发结果:", [(d.get("code"), d.get("message")) for d in out])

    # 2) 串行 30 张（其余房间，每房一张，本应全部成功）
    fail5000 = 0
    dist: dict[int, int] = {}
    for i in range(30):
        d = upload(files[i % len(files)], rooms[i + 1])
        dist[d.get("code")] = dist.get(d.get("code"), 0) + 1
        if d.get("code") == 5000:
            fail5000 += 1
    print(f"并发后串行 30 张响应分布: {dist}；5000 次数 = {fail5000}")
    if fail5000 > 0:
        print(f"[复现成功] DEFECT-STG4-1：OCR_CONCURRENCY=2 并发污染引擎，{fail5000}/30 张 5000")
        return 1
    print("[未复现] 并发后未出现 5000（可能引擎本次未被污染，可重跑或确认配置）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
