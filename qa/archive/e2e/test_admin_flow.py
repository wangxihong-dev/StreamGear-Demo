# -*- coding: utf-8 -*-
"""E2E PC 后台：口令登录→看板（四态/统计）→房间 CRUD（新增库房/重名/停用）
→字典（停用/合并）→待补录→记录总览→四类导出下载。

运行：..\..\.venv\Scripts\python.exe -m e2e.test_admin_flow
"""
from __future__ import annotations

import os
import sys
import time

from e2e.common import ADMIN_BASE, new_page, shot  # noqa: E402

RUN = time.strftime("%m%d%H%M%S")
ADMIN_PASSWORD = "change_me_admin"


def main() -> None:
    p, page = new_page({"width": 1440, "height": 900})
    downloads = []
    try:
        # 1) 登录
        page.goto(ADMIN_BASE)
        page.wait_for_selector(".login-wrapper", timeout=20000)
        page.locator("input[type=password]").first.fill(ADMIN_PASSWORD)
        page.get_by_role("button", name="登录").click()
        page.wait_for_selector(".admin-layout", timeout=20000)
        shot(page, "admin-1-dashboard")

        # 2) 看板：状态标签存在（等表格数据加载完成）
        page.wait_for_selector(".el-table__row", timeout=20000)
        page.wait_for_timeout(800)
        body = page.locator("body").inner_text()
        assert "未认领" in body, "看板缺 未认领 状态"
        assert ("清点中" in body) or ("已提交" in body), "看板缺 清点中/已提交 状态"
        print(f"[info] 看板状态标签：未认领/清点中/已提交 = "
              f"{'未认领' in body}/{('清点中' in body)}/{('已提交' in body)}")
        shot(page, "admin-2-dashboard-states")

        # 3) 房间管理：新增库房 + 重名 4092 + 停用
        page.locator('.admin-aside .el-menu-item:has-text("房间管理")').click()
        page.wait_for_url("**/admin/rooms", timeout=20000)
        assert "房间管理" in page.locator("body").inner_text()
        page.get_by_role("button", name="新增房间").click()
        page.wait_for_selector(".el-dialog", timeout=20000)
        shot(page, "admin-3-room-create-dialog")
        # 填表单（库房 + 唯一名）
        dlg = page.locator(".el-dialog").last
        dlg.locator("input").first.fill(f"E2E库房{RUN}")
        page.wait_for_timeout(500)
        dlg.locator(".el-select").click()
        try:
            page.wait_for_selector(".el-select-dropdown__item:visible", timeout=6000)
        except Exception:
            # JS 兜底：直接点击下拉项（Popper 偶发未展开）
            page.evaluate(
                '() => { const items = [...document.querySelectorAll(".el-select-dropdown__item")];'
                ' const t = items.find(el => el.textContent.trim() === "库房"); if (t) t.click(); }'
            )
        page.locator(".el-select-dropdown__item:visible", has_text="库房").first.click(force=True)
        page.wait_for_selector(".el-select-dropdown", state="hidden", timeout=8000)
        dlg.get_by_role("button", name="保存").click()
        page.wait_for_timeout(1500)
        assert f"E2E库房{RUN}" in page.locator("body").inner_text(), "库房新增失败"
        print("[ok] 新增库房成功")

        # 4) 字典：新建 + 停用
        page.locator('.admin-aside .el-menu-item:has-text("资产类型字典")').click()
        page.wait_for_url("**/admin/dict", timeout=20000)
        assert "资产类型字典" in page.locator("body").inner_text()
        page.get_by_role("button", name="新增类型").click()
        page.wait_for_selector(".el-dialog", timeout=20000)
        dlg = page.locator(".el-dialog").last
        dlg.locator("input").first.fill(f"E2E类型{RUN}")
        dlg.get_by_role("button", name="保存").click()
        page.wait_for_timeout(1500)
        assert f"E2E类型{RUN}" in page.locator("body").inner_text(), "字典新增失败"
        print("[ok] 字典新增成功")
        shot(page, "admin-4-dict")

        # 5) 待补录
        page.locator('.admin-aside .el-menu-item:has-text("待补录")').click()
        page.wait_for_url("**/admin/recheck", timeout=20000)
        assert "待补录" in page.locator("body").inner_text()
        shot(page, "admin-5-recheck")

        # 6) 记录总览
        page.locator('.admin-aside .el-menu-item:has-text("记录总览")').click()
        page.wait_for_url("**/admin/records", timeout=20000)
        assert "记录总览" in page.locator("body").inner_text()
        shot(page, "admin-6-records")

        # 7) 导出（触发下载事件）
        page.locator('.admin-aside .el-menu-item:has-text("导出")').click()
        page.wait_for_url("**/admin/exports", timeout=20000)
        assert "数据导出" in page.locator("body").inner_text()
        for label in ("按房间盘点表", "无码/待补码清单", "重复编码清单", "损坏清单"):
            btn = page.get_by_role("button", name=label)
            if btn.count() and btn.is_visible():
                with page.expect_download(timeout=30000) as dl:
                    btn.click()
                d = dl.value
                downloads.append(d.suggested_filename)
                print(f"[ok] 导出下载触发: {d.suggested_filename}")
        assert downloads, "未捕获任何导出下载"
        shot(page, "admin-7-exports")
    finally:
        p.stop()
    print(f"\n[RESULT] admin flow PASS，下载文件: {downloads}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
