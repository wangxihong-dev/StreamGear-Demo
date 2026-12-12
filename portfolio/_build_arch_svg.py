# -*- coding: utf-8 -*-
# Generate a standalone, editable SVG of the StreamGear architecture.
import pathlib

W, H = 7228, 1200
X0, XR = 34, 1494          # content left/right
TAGW = 150
PAD = 20
MX = X0 + TAGW + PAD       # modules region left
MR = XR - PAD              # modules region right
MW = MR - MX
GAP = 12
FONT = "Microsoft YaHei, PingFang SC, Arial, sans-serif"

parts = []
def add(s): parts.append(s)
def esc(t): return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">')
add('<rect x="0" y="0" width="%d" height="%d" fill="#ffffff"/>' % (W, H))
add(f'<rect x="{X0}" y="20" width="{XR-X0}" height="{H-40}" rx="14" fill="#ffffff" stroke="#e2e8f0"/>')

# Title
add(f'<text x="{W/2}" y="66" text-anchor="middle" font-size="33" font-weight="700" fill="#0f3a5c">StreamGear 直播间设备智能清点系统 · 总体架构图</text>')
add(f'<text x="{W/2}" y="98" text-anchor="middle" font-size="17" fill="#5b7186">私有化本地部署 · 内网运行 · 拍照即识别 · 全流程可追溯（v0.3.1）</text>')

y = 118

def tag(x, y, h, fill, name, en):
    add(f'<rect x="{x}" y="{y}" width="{TAGW}" height="{h}" rx="10" fill="{fill}"/>')
    add(f'<text x="{x+TAGW/2}" y="{y+h/2-8}" text-anchor="middle" font-size="21" font-weight="700" fill="#ffffff">{name}</text>')
    add(f'<text x="{x+TAGW/2}" y="{y+h/2+18}" text-anchor="middle" font-size="12.5" fill="#eaf0f5" letter-spacing="1">{en}</text>')

def module(x, y, w, h, fill, stroke, name, desc_lines):
    add(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
    add(f'<text x="{x+w/2:.1f}" y="{y+h/2-12}" text-anchor="middle" font-size="18" font-weight="700" fill="#16384f">{esc(name)}</text>')
    for i, ln in enumerate(desc_lines):
        add(f'<text x="{x+w/2:.1f}" y="{y+h/2+12+i*18}" text-anchor="middle" font-size="12.5" fill="#6b7f92">{esc(ln)}</text>')

def layer(y, h, tagfill, tagname, tagen, mods, fills, strokes):
    tag(X0, y, h, tagfill, tagname, tagen)
    n = len(mods)
    w = (MW - (n-1)*GAP)/n
    for i, (nm, ds) in enumerate(mods):
        x = MX + i*(w+GAP)
        module(x, y, w, h, fills, strokes, nm, ds)
    return y

def arrow(y, label):
    cx = W/2
    add(f'<polygon points="{cx-7},{y+4} {cx+7},{y+4} {cx},{y+14}" fill="#90a4b8"/>')
    add(f'<text x="{cx+18}" y="{y+13}" font-size="15" fill="#7e93a7">{label}</text>')
    return y+22

# Layer 1
h = 116
layer(y, h, "#1f7a8c", "终端层", "CLIENT", [
    ("H5 手机端", ["技术人员：拍照识别 · 颜色认领", "清点提交 · 手动/无码登记"]),
    ("PC 管理后台", ["管理员：批次管理 · 房间/设备", "待办工作台 · 台账 · 看板"]),
], "#f2f9fa", "#9fc6cf")
y += h
y = arrow(y+6, "浏览器 / 内网访问（H5 与后台同一套后端）")

h = 100
layer(y, h, "#2a6f97", "接入层", "API", [
    ("FastAPI / Uvicorn", ["REST API 统一接口 · 鉴权与口令登录"]),
    ("静态资源服务", ["/uploads 照片与缩略图 · 批次地图"]),
], "#f1f7fb", "#a9c4d8")
y += h
y = arrow(y+6, "请求 / 响应")

h = 104
layer(y, h, "#2b7f7a", "业务服务层", "SERVICE", [
    ("批次管理", ["集中/日常盘点 · 批次地图"]),
    ("颜色认领", ["分区认领 · 责任到人"]),
    ("设备记录", ["三级查重 · 重复处理"]),
    ("房间管理", ["启用/停用 · 强制级联删除"]),
    ("待办 / 台账", ["6 类待办 · 跨批次台账"]),
    ("看板 / 催办", ["进度可视化 · 一键催办"]),
], "#f1f9f7", "#a9cdc9")
y += h
y = arrow(y+6, "调用识别引擎")

h = 104
layer(y, h, "#c2703d", "识别引擎层", "LOCAL AI", [
    ("PaddleOCR（本地离线）", ["文本检测 det · 文本识别 rec · 方向分类 cls"]),
    ("二维码解码", ["标签二维码兜底识别"]),
    ("绿/黄/橙三级置信度", ["高置信自动入库 · 低置信重拍/手动"]),
], "#fdf6f0", "#ddb59a")
y += h
y = arrow(y+6, "读写数据 / 读取本地模型")

h = 100
layer(y, h, "#3a5a8c", "数据层", "DATA", [
    ("MySQL 数据库（5 张表）", ["stocktake · room · room_claim · device_record · asset_type_dict"]),
    ("本地文件存储", ["标签照片 · 缩略图 · 损坏照 · 批次地图"]),
], "#f3f6fb", "#b3c2d8")
y += h + 16

# Layer 6 environment
h = 118
tag(X0, y, h, "#5a6b7b", "运行环境", "ON-PREMISE")
env = [
    ("公司内网 / 普通 PC", ["CPU 运行 · 无需 GPU"]),
    ("一键启动", ["MySQL→后端→前端"]),
    ("数据安全", ["本地存储 · 可备份恢复"]),
    ("离线可用", ["模型预置 · 不依赖公网"]),
]
n = len(env); w = (MW-(n-1)*GAP)/n
# inner container
add(f'<rect x="{MX}" y="{y}" width="{MW}" height="{h}" rx="10" fill="#f6f8fa" stroke="#c2ccd6" stroke-width="1.5"/>')
inner_pad = 16
iw = (MW-2*inner_pad-(n-1)*GAP)/n
for i,(nm,ds) in enumerate(env):
    x = MX+inner_pad+i*(iw+GAP)
    module(x, y+22, iw, h-44, "#ffffff", "#c2ccd6", nm, ds)
y += h + 18

# Note
ny = y
add(f'<rect x="{X0}" y="{ny}" width="{XR-X0}" height="86" rx="8" fill="#f0f6fb"/>')
add(f'<rect x="{X0}" y="{ny}" width="5" height="86" fill="#2a6f97"/>')
add(f'<text x="{X0+22}" y="{ny+32}" font-size="14.5" font-weight="700" fill="#2b4d68">架构说明</text>')
add(f'<text x="{X0+100}" y="{ny+32}" font-size="14.5" fill="#35516a">系统采用经典分层架构，AI 仅在“识别录入”环节，其余盘点流程（认领、查重、台账、看板）均为确定性业务逻辑；</text>')
add(f'<text x="{X0+22}" y="{ny+58}" font-size="14.5" fill="#35516a">全部组件可在公司内网一台普通 PC 上运行，OCR 模型与照片均本地存储，不联网、不触发公网下载，数据可备份、可恢复。</text>')
y = ny+86

add(f'<text x="{XR}" y="{y+24}" text-anchor="end" font-size="12.5" fill="#93a3b3">StreamGear 直播间设备智能清点系统 · 总体架构图（求职作品集）</text>')
add('</svg>')

out = pathlib.Path(__file__).resolve().with_name("architecture.svg")
out.write_text("\n".join(parts), encoding="utf-8")
print("SVG written:", out, "final y =", y)
