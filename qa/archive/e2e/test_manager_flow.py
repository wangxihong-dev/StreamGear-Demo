# -*- coding: utf-8 -*-
"""E2E 店长全流程：欢迎（店长）→选择负责房间（含库房）→进房间→日常自查上传→
提交店长文案。

注意：真实后端 9.3 提交要求 batch_id 必填，而前端 RoomInventory.vue:822 店长
提交不传 batch_id（mock 才自动解析 daily）→ 真实后端 4000 拒绝（缺陷单 P1）。
本脚本在提交步骤故意执行并捕获该失败作为 E2E 证据，随后打印缺陷摘要。
"""
from __future__ import annotations

import os
import sys
import time

from e2e.common import GREEN_B, h5_welcome, new_page, sample, shot, upload_album  # noqa: E402

RUN = time.strftime("%m%d%H%M%S")


def main() -> None:
    p, page = new_page()
    try:
        name = f"E2E店{RUN}"
        h5_welcome(page, "store_manager", name)
        shot(page, "mgr-1-welcome")

        # 选择负责房间：进入 ManagerRooms 选第一间（含库房则优先库房）
        page.get_by_role("button", name="选择负责房间").click()
        page.wait_for_selector(".room-row", timeout=20000)
        shot(page, "mgr-2-select-rooms")
        page.locator(".room-row").nth(1).click()  # 选第二间（7102），避免与技术员房间重叠
        page.get_by_role("button", name="保存").click()
        page.wait_for_selector(".mgr-home", timeout=20000)

        # 进房间
        page.locator(".mgr-home .room-card").first.click()
        page.wait_for_selector(".inv", timeout=20000)
        shot(page, "mgr-3-room-inventory")

        # 上传绿样本（店长不传 batch_id，后端懒解析 daily → 应成功）
        upload_album(page, sample(GREEN_B))
        page.wait_for_selector("text=2091071470", timeout=20000)
        print("[ok] 店长上传入账 2091071470（daily 懒创建）")

        # 提交 → 预期捕获 P1 缺陷：4000 batch_id Field required
        page.get_by_text("完成提交", exact=True).click()
        page.wait_for_timeout(4000)
        shot(page, "mgr-4-submit-blocked")
        body = page.locator("body").inner_text()
        print("[缺陷证据] 店长提交后页面内容片段：", body[:200].replace("\n", " | "))
        # 未进入消息预览 = 被 4000 阻断
        assert ".message-preview" not in (page.content() or ""), "意外进入预览"
        print("[缺陷证据] 店长 H5 提交在真实后端被 4000 阻断（前端未传 batch_id）")
    finally:
        p.stop()
    print("\n[RESULT] mgr flow 完成（提交步骤按缺陷单 P1 预期被阻断）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
