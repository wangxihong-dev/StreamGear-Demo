# -*- coding: utf-8 -*-
"""阶段4 探针：干净环境串行验证（不经过并发用例）。
A) 黄样本同房连传两次 → 第二次响应与 .tmp 残留；
B) 26 房间 50 连发（正确切片）→ 是否出现 5000。
"""
import glob
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))
import httpx  # noqa: E402

BASE = "http://127.0.0.1:8000/api/v1"
SAMPLES = r"D:\StreamGear-Demo\samples"
YELLOW = "demo-label-01.jpg"  # 2091071808 黄

admin = httpx.Client(base_url=BASE, timeout=60)
r = admin.post("/admin/auth/login", json={"password": "admin"})
print("admin login:", r.status_code)
client = httpx.Client(base_url=BASE, timeout=60)

b = client.post("/batches/full-zone/today", json={"created_by_name": "探针队长"})
batch_id = b.json()["data"]["batch_id"]
print("batch:", batch_id)


def make_room(name):
    rr = admin.post("/admin/rooms", json={"room_name": name, "room_no": name,
                                          "room_type": "live_room", "floor": 99})
    return rr.json()["data"]["room_id"]


def upload(fn, room, name):
    with open(os.path.join(SAMPLES, fn), "rb") as f:
        return client.post("/recognition/upload",
                           files={"file": (fn, f, "image/jpeg")},
                           data={"batch_id": str(batch_id), "room_id": str(room),
                                 "photographer_role": "tech", "photographer_name": name})


def tmp_count():
    d = r"D:\StreamGear-Demo\backend\uploads\.tmp"
    return len([x for x in os.listdir(d) if x.endswith(".jpg")]) if os.path.isdir(d) else 0


# ---- A) 黄样本同房连传两次 ----
print("\n===== A) 黄样本同房重复上传 =====")
ra = make_room(f"QA黄重复{int(time.time())%100000}")
client.post("/claims", json={"batch_id": batch_id, "zone_color": "red",
                             "room_ids": [ra], "role": "tech", "claimer_name": "黄探针"})
u1 = upload(YELLOW, ra, "黄探针").json()
print("第1次:", u1.get("code"), u1.get("data", {}).get("branch") if isinstance(u1.get("data"), dict) else None,
      u1.get("message"))
u2 = upload(YELLOW, ra, "黄探针").json()
print("第2次:", u2.get("code"), u2.get("data", {}).get("branch") if isinstance(u2.get("data"), dict) else None,
      u2.get("message"))
print("A 后 .tmp 残留:", tmp_count())

# ---- B) 26 房间 50 连发（串行，无并发前置） ----
print("\n===== B) 26 房间串行 50 连发 =====")
files = sorted(os.path.basename(x) for x in glob.glob(os.path.join(SAMPLES, "*.jpg")))
rooms = [make_room(f"QA50-{i}-{int(time.time())%100000}") for i in range(26)]
client.post("/claims", json={"batch_id": batch_id, "zone_color": "red",
                             "room_ids": rooms, "role": "tech", "claimer_name": "性能50"})
codes = {}
fail5000 = 0
for i in range(50):
    fn = files[i % 26]
    room = rooms[i % 26]
    d = upload(fn, room, "性能50").json()
    c = d.get("code")
    codes[c] = codes.get(c, 0) + 1
    if c == 5000:
        fail5000 += 1
        if fail5000 <= 3:
            print(f"  5000 @ 第{i+1}次 {fn[:24]}")
print("响应码分布:", codes)
print("5000 次数:", fail5000)
print("B 后 .tmp 残留:", tmp_count())
