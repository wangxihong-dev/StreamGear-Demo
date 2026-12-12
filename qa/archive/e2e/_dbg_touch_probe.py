# -*- coding: utf-8 -*-
"""快速测量 van-nav-bar 右侧"完成提交"的实际热区。"""
from e2e.common import (claim_first_room, enter_first_room, h5_welcome, new_page,
                        tech_create_batch_if_needed)

p, page = new_page(viewport={"width": 360, "height": 740})
try:
    h5_welcome(page, "tech", "热区探针")
    tech_create_batch_if_needed(page)
    claim_first_room(page, "红")
    enter_first_room(page)
    page.wait_for_selector(".inv__submit")
    info = page.evaluate(
        """() => {
            const span = document.querySelector('.inv__submit');
            const right = document.querySelector('.van-nav-bar__right');
            const bar = document.querySelector('.van-nav-bar');
            const r = el => { const x = el.getBoundingClientRect(); return {w: Math.round(x.width), h: Math.round(x.height)}; };
            return {span: r(span), right: r(right), bar: r(bar)};
        }""")
    print(info)
finally:
    page.context.browser.close()
    p.stop()
