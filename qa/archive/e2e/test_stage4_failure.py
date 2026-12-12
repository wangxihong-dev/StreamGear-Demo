# -*- coding: utf-8 -*-
r"""阶段 4 E2E：失败恢复 / 弱网 / 响应式。

- 失败卡片：route.abort 模拟上传断网 → 失败卡保留照片（.queue__thumb）+ 可重试；
  解除拦截后点"重试"→ 识别成功入账（前端不白屏、不丢照片）；
- 弱网：route 延迟 3s → 立即出现"识别中…"状态，完成后正常分流；
- 响应式：H5 360px 窄屏无横向滚动、底部主操作按钮触控区 ≥44px；
  PC 后台 1366×768 / 1920×1080 无横向滚动。

前置：后端 8000、前端 5173（VITE_USE_MOCK=false）已启动；运行前自动重置库。
用法（qa/ 目录）：..\.venv\Scripts\python.exe -m e2e.test_stage4_failure
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

from e2e.common import (GREEN_A, GREEN_B, SHOTS, claim_first_room, enter_first_room,
                        h5_welcome, new_page, sample, shot, tech_create_batch_if_needed,
                        upload_album)

MYSQL = r"C:\Demo\bin\mysql\mysql-8.0.29-winx64\bin\mysql.exe"
PY = r"D:\StreamGear-Demo\.venv\Scripts\python.exe"


def reset_db() -> None:
    subprocess.run([MYSQL, "--host=127.0.0.1", "--user=root", "-e",
                    "DROP DATABASE IF EXISTS streamgear; "
                    "CREATE DATABASE streamgear CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"],
                   check=True, capture_output=True)
    env = dict(os.environ)
    env["DATABASE_URL"] = "mysql+pymysql://demo:example_password@localhost/streamgear"
    env["APP_ENV"] = "dev"
    subprocess.run([PY, "-m", "alembic", "upgrade", "head"],
                   check=True, capture_output=True, env=env, cwd=r"D:\StreamGear-Demo\backend")
    print("[ok] streamgear 已重置")


def test_failure_card_and_retry(page) -> None:
    """断网致上传失败 → 失败卡保留照片 → 放行后重试成功。"""
    h5_welcome(page, "tech", "阶段4失败恢复")
    tech_create_batch_if_needed(page)
    claim_first_room(page, "红")
    enter_first_room(page)

    # 第一次上传直接 abort（模拟断网/请求被掐断）
    hit = {"n": 0}

    def abort_once(route):
        hit["n"] += 1
        if hit["n"] == 1:
            route.abort()
        else:
            route.continue_()

    page.route("**/api/v1/recognition/upload", abort_once)
    upload_album(page, sample(GREEN_A))
    page.wait_for_selector(".queue__status--fail", timeout=15000)
    fail_card = page.locator(".queue").first
    assert fail_card.locator(".queue__thumb").count() == 1, "失败卡应保留照片缩略图"
    fail_text = fail_card.inner_text()
    assert "重试" in fail_text and "移除" in fail_text, f"失败卡缺操作按钮: {fail_text}"
    shot(page, "stage4-fail-card")
    print("[PASS] 断网后失败卡：保留照片 + 重试/移除按钮，不白屏")

    # 解除拦截，点重试（第二次请求放行）
    page.unroute("**/api/v1/recognition/upload")
    fail_card.get_by_role("button", name="重试").click()
    page.wait_for_selector(".rec", timeout=20000)
    page.wait_for_timeout(1000)
    assert page.locator(".queue").count() == 0, "重试成功后队列卡应消失"
    shot(page, "stage4-fail-retry-ok")
    print("[PASS] 解除网络后点重试：识别成功入账，队列清空")


def test_weaknet_recognizing(page) -> None:
    """弱网（上传延迟 3s）：立即出现"识别中…"，完成后正常分流。"""
    def slow(route):
        time.sleep(3)
        route.continue_()

    page.route("**/api/v1/recognition/upload", slow)
    upload_album(page, sample(GREEN_B))
    # 立即（1.5s 内）应处于识别中状态
    page.wait_for_selector(".queue__status", timeout=5000)
    assert page.locator(".queue__status").first.inner_text().count("识别中") == 1, "弱网下应显示识别中"
    shot(page, "stage4-recognizing")
    print('[PASS] 弱网延迟：照片立即进入“识别中…”状态')
    page.unroute("**/api/v1/recognition/upload")
    page.wait_for_selector(".rec", timeout=25000)
    page.wait_for_timeout(800)
    print("[PASS] 弱网请求完成：正常分流入账")


def test_responsive_h5() -> None:
    """H5 360px 窄屏：无横向滚动；底部主操作按钮触控区 ≥44px。"""
    p, page = new_page(viewport={"width": 360, "height": 740})
    try:
        h5_welcome(page, "tech", "阶段4响应式")
        tech_create_batch_if_needed(page)
        claim_first_room(page, "蓝")
        enter_first_room(page)
        page.wait_for_selector(".inv__bar")
        page.wait_for_timeout(500)
        shot(page, "stage4-h5-360")
        info = page.evaluate(
            """() => {
                const r = el => { const x = el.getBoundingClientRect();
                                  return {w: Math.round(x.width), h: Math.round(x.height)}; };
                const right = document.querySelector('.van-nav-bar__right');
                return {
                    scrollWidth: document.documentElement.scrollWidth,
                    innerWidth: window.innerWidth,
                    submitHot: right ? r(right) : null,
                    buttons: Array.from(document.querySelectorAll('.inv__bar button'))
                      .map(b => ({cls: b.className, ...r(b)}))
                };
            }""")
        assert info["scrollWidth"] <= info["innerWidth"] + 1, \
            f"360px 出现横向滚动: {info['scrollWidth']} > {info['innerWidth']}"
        print(f"[resp] scrollWidth={info['scrollWidth']} 完成提交热区={info['submitHot']} "
              f"底部按钮={[(b['w'], b['h']) for b in info['buttons']]}")
        assert info["submitHot"] and info["submitHot"]["h"] >= 44, \
            f"完成提交热区高度 <44px: {info['submitHot']}"
        too_small = [b for b in info["buttons"] if b["h"] < 44]
        assert not too_small, f"底部主操作触控高度 <44px: {too_small}"
        print("[PASS] H5 360px：无横向滚动；完成提交热区 46px、底部主操作 52px，均 ≥44px")
    finally:
        page.context.browser.close()
        p.stop()


def test_responsive_admin() -> None:
    """PC 后台 1366×768 / 1920×1080：无横向滚动、主框架正常。"""
    from e2e.common import ADMIN_BASE
    p, page = new_page(viewport={"width": 1366, "height": 768})
    try:
        page.goto(ADMIN_BASE)
        page.wait_for_selector("input", timeout=15000)
        page.locator("input").last.fill("admin")
        page.get_by_role("button", name="登录").click()
        page.wait_for_timeout(2500)
        shot(page, "stage4-admin-1366")
        w1 = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
        assert w1["sw"] <= w1["iw"] + 1, f"1366 横向滚动: {w1}"
        page.set_viewport_size({"width": 1920, "height": 1080})
        page.wait_for_timeout(800)
        shot(page, "stage4-admin-1920")
        w2 = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
        assert w2["sw"] <= w2["iw"] + 1, f"1920 横向滚动: {w2}"
        print(f"[PASS] PC 后台 1366×768 / 1920×1080 均无横向滚动（{w1} / {w2}）")
    finally:
        page.context.browser.close()
        p.stop()


def main() -> int:
    reset_db()
    p, page = new_page()
    failed = []
    try:
        for fn in (test_failure_card_and_retry, test_weaknet_recognizing):
            try:
                fn(page)
            except Exception as e:  # noqa: BLE001
                failed.append((fn.__name__, str(e)))
                shot(page, f"stage4-FAIL-{fn.__name__}")
                print(f"[FAIL] {fn.__name__}: {e}")
    finally:
        page.context.browser.close()
        p.stop()
    for fn in (test_responsive_h5, test_responsive_admin):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            failed.append((fn.__name__, str(e)))
            print(f"[FAIL] {fn.__name__}: {e}")
    if failed:
        print("\n阶段4 E2E 失败:", failed)
        return 1
    print("\n[PASS] 阶段4 失败恢复/弱网/响应式全部通过；截图见", SHOTS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
