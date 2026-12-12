# -*- coding: utf-8 -*-
"""接口契约联调公共夹具（httpx，真实后端 127.0.0.1:8000）。

使用说明：
- 前置：后端已启动（qa/README 步骤 3）、联调库 streamgear 已迁移；
- 测试对数据做隔离：批次使用当天唯一 full_zone；房间/人名/字典名用 run_id 后缀，
  可重复执行；如需完全干净环境先按 qa/README 重置 streamgear 库再跑；
- room_pool：会话级一次性建 95 间专用房间，测试用 pool[i] 引用，避免 room_id+N 悬空；
- 池切片分配（勿重叠）：test_b=pool[0..2]、test_c=pool[3..17]、test_d=pool[18..34]、
  test_e=pool[35..45]、test_f=pool[46..59]、test_h=pool[0..25]+40；test_i=pool[60..90]
  （60 并发认领/61 并发上传/62..87 五十连发/88 非法文件/89..90 导出）；同一批次的认领/上传需各占独立房间；
- 店长提交注意：真实后端 9.3 要求 batch_id 必填（契约如此），与前端/mock 懒解析不同，
  相关用例显式传 daily batch_id，缺省行为在 test_e 中固定为缺陷断言；
- 关闭批次测试（test_z_*）放在最后，会结束当天批次，跑完后如需继续请重置库；
- 注意：admin fixture 用独立客户端做登录，避免 Set-Cookie 污染共享 client（曾导致
  "无 cookie 导出返回 200"的假象）。
"""
from __future__ import annotations

import itertools
import os
import time

import httpx
import pytest

BASE = "http://127.0.0.1:8000/api/v1"
SAMPLES_DIR = r"D:\StreamGear-Demo\samples"


def _load_admin_password() -> str:
    """与后端 config env_file 顺序一致（backend/.env、仓库根 .env）读取真实口令，
    读不到再回落 config.py 默认值。本机当前由 D:\\project\\.env 覆盖。"""
    for path in (r"D:\StreamGear-Demo\backend\.env", r"D:\StreamGear-Demo\.env"):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("ADMIN_PASSWORD="):
                        return line.split("=", 1)[1].strip()
    return "change_me_admin"


ADMIN_PASSWORD = _load_admin_password()  # 实际生效口令（报告记录来源，不打印生产密钥）"

# run_id 保证同一库可重复执行（人名/房间名/类型名唯一化）
RUN_ID = time.strftime("%m%d%H%M%S") + os.urandom(2).hex()

# 样本 → 预期（依据 scripts.eval_recognition 评测真值，阶段 3 复核）
SAMPLE_GREEN_BARCODE = "demo-label-01.jpg"      # 2091070414
SAMPLE_GREEN_QRCODE = "demo-label-01.jpg"      # 采集卡2091082154
SAMPLE_GREEN_A = "demo-label-01.jpg"            # 2091070878 A型
SAMPLE_GREEN_INVERTED = "demo-label-01.jpg"    # 2091070664 180°倒置
SAMPLE_YELLOW = "demo-label-01.jpg"            # 2091071808 疑似
SAMPLE_YELLOW_2 = "demo-label-01.jpg"          # 2091070592 疑似
SAMPLE_ORANGE = "demo-label-01.jpg"            # 无标签 橙


def sample_path(name: str) -> str:
    return os.path.join(SAMPLES_DIR, name)


def uniq(prefix: str) -> str:
    return f"{prefix}{RUN_ID}"


_room_counter = itertools.count(1)


@pytest.fixture(scope="session")
def client() -> httpx.Client:
    with httpx.Client(base_url=BASE, timeout=60.0) as c:
        yield c


@pytest.fixture(scope="session")
def admin() -> httpx.Client:
    """带 admin_token cookie 的客户端。

    登录用独立临时客户端发起，token 从 Set-Cookie 提取后注入专属 client，
    避免污染共享 client 的 cookie jar。
    """
    with httpx.Client(base_url=BASE, timeout=30.0) as login_client:
        resp = login_client.post("/admin/auth/login", json={"password": ADMIN_PASSWORD})
    assert resp.status_code == 200, f"admin login failed: {resp.status_code} {resp.text}"
    body = resp.json()
    assert body["code"] == 0, body
    set_cookie = resp.headers.get("set-cookie", "")
    assert "admin_token=" in set_cookie, "login 未下发 admin_token cookie"
    token = _extract_token(set_cookie)
    c = httpx.Client(base_url=BASE, timeout=60.0, cookies={"admin_token": token})
    yield c


def _extract_token(set_cookie: str) -> str:
    for part in set_cookie.split(";"):
        part = part.strip()
        if part.startswith("admin_token="):
            return part[len("admin_token="):]
    return ""


@pytest.fixture(scope="session")
def today_full_zone_batch(client: httpx.Client) -> dict:
    """当天 full_zone 批次（幂等创建）。"""
    resp = client.post("/batches/full-zone/today", json={"created_by_name": uniq("QA队长")})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["code"] == 0, body
    return body["data"]


@pytest.fixture(scope="session")
def room_pool(admin: httpx.Client) -> list[int]:
    """会话级 70 间专用房间 id 列表（插入序，供各测试用 pool[i] 引用）。

    注意：测试模块禁止 `from conftest import room_pool`（会把 fixture 函数引入
    模块命名空间，导致 pytest 视为模块级覆盖、session 缓存失效、每模块重执行）。
    """
    ids = []
    for i in range(95):
        name = uniq(f"QA池{i}")
        resp = admin.post("/admin/rooms", json={
            "room_name": name, "room_no": name, "room_type": "live_room",
            "floor": 99, "owner_store_manager": None, "remark": "qa-pool",
        })
        assert resp.status_code == 200, resp.text
        ids.append(resp.json()["data"]["room_id"])
    return ids


@pytest.fixture()
def a_room(admin: httpx.Client) -> dict:
    """新建一个专用直播间（enabled=1，名字每次调用唯一）。"""
    name = uniq(f"QA房{next(_room_counter)}")
    resp = admin.post("/admin/rooms", json={
        "room_name": name,
        "room_no": name,
        "room_type": "live_room",
        "floor": 99,
        "owner_store_manager": None,
        "remark": "qa-fixture",
    })
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


def upload_photo(client: httpx.Client, sample_name: str, room_id: int, batch_id: int | None,
                 role: str = "tech", name: str | None = None, extra: dict | None = None) -> httpx.Response:
    """真实样本上传识别。"""
    with open(sample_path(sample_name), "rb") as f:
        files = {"file": (sample_name, f, "image/jpeg")}
        data = {
            "room_id": str(room_id),
            "photographer_role": role,
            "photographer_name": name or uniq("QA拍"),
        }
        if batch_id is not None:
            data["batch_id"] = str(batch_id)
        if extra:
            data.update(extra)
        return client.post("/recognition/upload", files=files, data=data)


def manual_record(client: httpx.Client, room_id: int, batch_id: int | None, name: str,
                  asset_no: str, retry_count: int = 3, asset_type: str | None = None,
                  asset_name: str | None = None, role: str = "tech") -> httpx.Response:
    """8.2 手动输入建记录（编号唯一化用于构造干净 normal 记录，绕开样本复用污染）。"""
    with open(sample_path(SAMPLE_ORANGE), "rb") as f:
        files = {"file": ("manual.jpg", f, "image/jpeg")}
        data = {"room_id": str(room_id), "photographer_role": role,
                "photographer_name": name, "asset_no": asset_no, "retry_count": str(retry_count)}
        if batch_id is not None:
            data["batch_id"] = str(batch_id)
        if asset_type:
            data["asset_type"] = asset_type
        if asset_name:
            data["asset_name"] = asset_name
        return client.post("/records/manual", files=files, data=data)
