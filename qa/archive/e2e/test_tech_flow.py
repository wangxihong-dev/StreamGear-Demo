# -*- coding: utf-8 -*-
"""E2E 技术人员全流程：欢迎→建批次→颜色认领→进房间→绿/黄/橙/灰四分支上传
→4090 重复硬拦截→黄确认→橙手动输入→无码三必填→提交→消息预览/复制。

运行：..\..\.venv\Scripts\python.exe -m e2e.test_tech_flow
前置：streamgear 已重置、后端/前端已启动（见 qa/README）。
"""
from __future__ import annotations

import os
import sys
import time

from e2e.common import (GREEN_A, GREEN_B, ORANGE, YELLOW, claim_first_room,  # noqa: E402
                    enter_first_room, h5_welcome, new_page, sample, shot,
                    tech_create_batch_if_needed, upload_album, wait_record_card)

RUN = time.strftime("%m%d%H%M%S")


def main() -> None:
    p, page = new_page()
    ok = True
    try:
        # 1) 欢迎页：技术员身份
        name = f"E2E技{RUN}"
        h5_welcome(page, "tech", name)
        shot(page, "tech-1-welcome-enter")

        # 2) 建批次
        tech_create_batch_if_needed(page)
        shot(page, "tech-2-batch-card")

        # 3) 认领（红色，第一间可认领房间）
        page.get_by_role("button", name="认领房间").first.click()
        room_id = claim_first_room(page, "红")
        print(f"[ok] 认领房间 room_id={room_id}")
        shot(page, "tech-3-claimed-home")

        # 4) 进房间，上传绿样本 → 绿卡入账
        enter_first_room(page)
        upload_album(page, sample(GREEN_A))
        wait_record_card(page)
        page.wait_for_selector("text=2091070878", timeout=15000)
        print("[ok] 绿样本自动入账 2091070878")
        shot(page, "tech-4-green-card")

        # 5) 同编号再拍 → 4090 硬拦截弹窗（四要素）
        upload_album(page, sample(GREEN_A))
        dlg = page.locator(".hard-block-popup")
        dlg.wait_for(state="visible", timeout=20000)
        dlg_text = dlg.inner_text()
        for kw in ("已拍过", "2091070878", "拍照人", "拍照时间"):
            assert kw in dlg_text, f"4090 弹窗缺关键字 {kw}: {dlg_text}"
        shot(page, "tech-5-4090-hardblock")
        dlg.get_by_role("button", name="我知道了").click()
        page.wait_for_selector(".hard-block-popup", state="hidden", timeout=10000)
        # 清单仍 1 条
        page.wait_for_timeout(800)
        assert page.locator(".rec").count() == 1, "重复上传产生了新记录"

        # 6) 黄样本 → 确认弹窗（放大+预填+疑似位高亮）→ 确认
        upload_album(page, sample(YELLOW))
        page.wait_for_selector(".yellow", timeout=20000)
        yel = page.locator(".yellow")
        assert yel.locator(".yellow__photo").count() == 1, "黄分支缺放大照片"
        field = yel.locator('input[placeholder="请核对并输入编号"]')
        assert field.input_value() == "2091071808", f"预填编号错误: {field.input_value()}"
        print("[注] 该样本 suspect_positions 为空，不强制断言疑似位高亮（后端单候选不产出）")
        shot(page, "tech-6-yellow-confirm")
        yel.get_by_role("button", name="确认编号").click()
        page.wait_for_selector("text=2091071808", timeout=15000)
        print("[ok] 黄确认入账 2091071808")

        # 7) 橙样本 → 重拍面板（≤3 次）→ 手动输入编号（满 3 次才开放入口）
        for i in range(1, 4):
            upload_album(page, sample(ORANGE))
            page.wait_for_selector(f".orange__count:has-text('第 {i} / 3')", timeout=20000)
            print(f"[ok] 橙分支第 {i} 次重拍（第 {i} / 3）")
            if i == 3:
                shot(page, "tech-7-orange-retake-3rd")
                page.locator(".orange").get_by_role("button", name="手动输入编号").click()
                break
            page.locator(".orange").get_by_role("button", name="重新拍摄").click()
        page.wait_for_selector(".manual", timeout=15000)
        page.locator(".manual input").first.fill("2091120001")
        shot(page, "tech-7b-manual-input")
        page.locator(".manual").get_by_role("button", name="提交编号").click()
        page.wait_for_selector("text=2091120001", timeout=15000)
        print("[ok] 橙分支手动输入入账 2091120001")

        # 8) 无码登记（三必填：照片/类型/名称）
        page.get_by_role("button", name="无码登记").click()
        page.wait_for_selector(".nocode", timeout=15000)
        nc = page.locator(".nocode")
        # 设备照片（MultiPhotoInput 相册）
        nc.locator(".multi-photo__file").nth(1).set_input_files(sample(ORANGE))
        # 类型选择器
        nc.locator(".nocode__cell", has_text="请选择资产类型").click()
        page.wait_for_selector(".type-picker", timeout=10000)
        shot(page, "tech-8-type-picker")
        page.locator(".type-picker .van-cell", has_text="散热器").first.click()
        page.wait_for_selector(".type-picker", state="hidden", timeout=8000)
        # 名称
        nc.locator('input[placeholder*="采集卡"]').fill("E2E 无码散热器")
        page.wait_for_timeout(600)
        shot(page, "tech-8-nocode-form")
        nc.get_by_role("button", name="保存无码记录").click()
        page.wait_for_selector(".nocode", state="hidden", timeout=15000)
        page.wait_for_selector("text=E2E 无码散热器", timeout=15000)
        print("[ok] 无码登记入账")

        # 9) 完成提交 → 消息预览（可编辑/删除/复制）
        page.get_by_text("完成提交", exact=True).click()
        page.wait_for_selector(".msg-page", timeout=20000)
        shot(page, "tech-9-message-preview")
        body = page.locator("body").inner_text()
        assert "群消息预览" in body
        assert "个房间" in body and "台设备" in body
        # 消息内容在 textarea 中（inner_text 取不到），断言 textarea 值
        card = page.locator(".msg-card").first
        msg_text = card.locator(".msg-card__text textarea").input_value()
        assert "7101" in msg_text and "直播间设备" in msg_text, f"预览文案异常: {msg_text[:80]}"
        assert "E2E 无码散热器" in msg_text, "预览文案未含无码记录"
        print("[ok] 消息预览生成（1 房间多设备，可编辑）")

        # 9a) 复制文本 → 剪贴板断言
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
        page.get_by_role("button", name="复制文本").first.click()
        page.wait_for_timeout(800)
        copied = page.evaluate("navigator.clipboard.readText()")
        assert "7101" in copied and "直播间设备" in copied, f"剪贴板内容异常: {copied[:80]}"
        print("[ok] 复制文本成功")

        # 10) 全部发送 → 未配置 Webhook → success=false 仅复制
        page.get_by_role("button", name="全部发送", exact=False).click()
        page.wait_for_selector(".msg-summary__warn", timeout=15000)
        shot(page, "tech-10-feishu-unconfigured")
        warn = page.locator(".msg-summary__warn").inner_text()
        assert "未配置" in warn, f"未出现未配置提示: {warn}"
        assert "发送失败" in card.inner_text(), "卡片未显示发送失败"
        print("[ok] 未配置 Webhook：发送 success=false 仅复制（成功发送留待现场 Webhook）")
    except Exception:
        ok = False
        shot(page, "tech-FAIL")
        raise
    finally:
        p.stop()
    print(f"\n[RESULT] tech flow {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
