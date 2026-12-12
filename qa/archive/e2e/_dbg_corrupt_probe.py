# -*- coding: utf-8 -*-
"""阶段4 失败恢复探针：截断 JPEG / 1x1 JPEG 触发识别失败，验证无半截记录、无 tmp 残留。"""
import glob
import io
import os
import time
import httpx

BASE = "http://127.0.0.1:8000/api/v1"
admin = httpx.Client(base_url=BASE, timeout=120)
admin.post("/admin/auth/login", json={"password": "admin"})
c = httpx.Client(base_url=BASE, timeout=120)
bid = c.post("/batches/full-zone/today", json={"created_by_name": "损坏探针"}).json()["data"]["batch_id"]
rid = str(int(time.time()))[-6:]
room = admin.post("/admin/rooms", json={"room_name": f"QA坏-{rid}", "room_no": f"QA坏-{rid}",
                                        "room_type": "live_room", "floor": 99}).json()["data"]["room_id"]
c.post("/claims", json={"batch_id": bid, "zone_color": "red", "room_ids": [room],
                        "role": "tech", "claimer_name": "坏探针"})
TMPDIR = r"D:\StreamGear-Demo\backend\uploads\.tmp"


def tmp_n():
    return len([x for x in os.listdir(TMPDIR) if x.endswith(".jpg")])


def up(label, content):
    before = tmp_n()
    d = c.post("/recognition/upload", files={"file": ("f.jpg", io.BytesIO(content), "image/jpeg")},
               data={"batch_id": str(bid), "room_id": str(room),
                     "photographer_role": "tech", "photographer_name": "坏探针"}).json()
    leak = tmp_n() - before
    br = d.get("data", {}).get("branch") if isinstance(d.get("data"), dict) else None
    print(f"{label}: code={d.get('code')} {d.get('message')} branch={br} tmp泄漏={leak}")
    return d


# 截断 50%
raw = open(sorted(glob.glob(r"D:\StreamGear-Demo\samples\*.jpg"))[0], "rb").read()
up("截断50% JPEG", raw[:len(raw) // 2])
# 1x1 白 JPEG（有效但无内容，应 orange 而非 5000）
tiny = bytes.fromhex(
    "ffd8ffe000104a46494600010100000100010000ffdb004300080606070605080707070909080a0c140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c20242e2720222c231c1c2837292c30313434341f27393d38323c2e333432ffdb0043010909090c0b0c180d0d1832211c213232323232323232323232323232323232323232323232323232323232323232323232323232323232323232323232323232323232ffc00011080001000103012200021101031101ffc4001400010000000000000000000000000000000008ffc4001410010000000000000000000000000000000000ffda000c03010002110100000000003f00b2c002ffd9")
up("1x1 JPEG", tiny)
rec = c.get(f"/rooms/{room}/records", params={"batch_id": bid}).json()
print("房间记录数:", len(rec["data"]["items"]),
      "status:", [x["status"] for x in rec["data"]["items"]])
