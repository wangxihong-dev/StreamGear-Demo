# -*- coding: utf-8 -*-
"""E2E 公共工具（Playwright sync API，真实后端 8000 + 关 mock 前端 5173）。

运行前置：后端已启动、前端 VITE_USE_MOCK=false 已启动、streamgear 库已重置
（qa/README「重置数据」；E2E 依赖 open 批次与干净房间）。截图输出 qa/shots/。
"""
from __future__ import annotations

import os
import time

from playwright.sync_api import Page, sync_playwright

H5_BASE = "http://localhost:5173/h5/"
ADMIN_BASE = "http://localhost:5173/admin/"
SHOTS = os.path.join(os.path.dirname(__file__), "..", "shots")
SAMPLES = r"D:\StreamGear-Demo\samples"

GREEN_A = "demo-label-01.jpg"        # 2091070878
GREEN_B = "demo-label-01.jpg"        # 2091071470
YELLOW = "demo-label-01.jpg"         # 疑似 2091071808
ORANGE = "demo-label-01.jpg"         # 无标签


def sample(name: str) -> str:
    return os.path.join(SAMPLES, name)


def shot(page: Page, name: str) -> str:
    """截图并返回路径（qa/shots/<name>.png）。"""
    os.makedirs(SHOTS, exist_ok=True)
    path = os.path.join(SHOTS, f"{name}-{time.strftime('%H%M%S')}.png")
    page.screenshot(path=path, full_page=False)
    print(f"[shot] {path}")
    return path


def new_page(viewport: dict | None = None):
    """启动 chromium（headless，接受下载）并返回 (playwright, page)。"""
    p = sync_playwright().start()
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(
        viewport=viewport or {"width": 390, "height": 844},
        device_scale_factor=2,
        is_mobile=False,
        locale="zh-CN",
        accept_downloads=True,
    )
    page = ctx.new_page()
    page.set_default_timeout(20000)
    page.set_default_navigation_timeout(30000)
    return p, page


def h5_welcome(page: Page, role: str, name: str) -> None:
    """欢迎页：选身份 + 填姓名 + 进入。"""
    page.goto(H5_BASE)
    page.wait_for_selector(".welcome")
    idx = 0 if role == "tech" else 1
    page.locator(".role-card").nth(idx).click()
    page.locator('input[placeholder="请填写你的姓名"]').fill(name)
    page.get_by_role("button", name="进入").click()


def tech_create_batch_if_needed(page: Page) -> None:
    """TechHome：无批次则一键创建今日集中盘点。"""
    page.wait_for_selector(".tech-home")
    # 等批次区异步渲染完成（创建按钮 或 批次卡 二选一出现），避免空态渲染竞态
    page.wait_for_selector(".batch-card, .sg-big-btn", timeout=15000)
    no_batch = page.get_by_role("button", name="创建今日集中盘点")
    if no_batch.count() > 0 and no_batch.is_visible():
        no_batch.click()
        page.wait_for_selector(".batch-card", timeout=15000)
    else:
        page.wait_for_selector(".batch-card", timeout=15000)


def claim_first_room(page: Page, color_label: str) -> str:
    """认领页：选颜色、勾选第一个可认领房间、提交；返回 room_id。"""
    # 进入认领页（batch-card 内按钮；等渲染稳定 + 重试规避 detached 竞态）
    page.wait_for_selector(".batch-card button", timeout=20000)
    for _ in range(5):
        try:
            page.locator(".batch-card button").first.click(timeout=5000)
            break
        except Exception:
            page.wait_for_timeout(800)
    page.wait_for_selector(".claim")
    page.locator(".color-block", has_text=color_label).click()
    row = page.locator(".room-row:not(.room-row--disabled)").first
    room_id = row.get_attribute("data-room-id")
    row.click()
    page.get_by_role("button", name="确认认领").click()
    # 回到 TechHome
    page.wait_for_selector(".tech-home")
    return room_id


def enter_first_room(page: Page) -> None:
    """TechHome 我的房间：点第一个 RoomCard 进入清点页。"""
    page.wait_for_selector(".my-rooms .room-card")
    page.locator(".my-rooms .room-card").first.click()
    page.wait_for_selector(".inv")


def upload_album(page: Page, file: str, input_index: int = 1) -> None:
    """RoomInventory 从相册上传（input_index=0 相机 / 1 相册）。"""
    page.locator(".photo-input__file").nth(input_index).set_input_files(file)


def wait_record_card(page: Page, timeout: int = 20000) -> None:
    page.wait_for_selector(".rec", timeout=timeout)
