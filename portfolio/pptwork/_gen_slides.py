# -*- coding: utf-8 -*-
import pathlib
BASE = pathlib.Path(__file__).resolve().parent

# palette
TEAL   = "rgba(20,82,94,1)"
TEAL2  = "rgba(31,122,140,1)"
RUST   = "rgba(194,112,61,1)"
BG     = "rgba(250,247,242,1)"
DARK   = "rgba(28,40,50,1)"
MUTED  = "rgba(95,113,128,1)"
LIGHTLN= "rgba(210,200,188,1)"
DARKBG = "rgba(16,42,48,1)"
WHITE  = "rgba(255,255,255,1)"
FONT   = "微软雅黑"

def esc(t): return t.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")

def slide_open(bg=BG):
    return (f'<slide xmlns="https://www.larkoffice.com/sml/2.0"><style><fill>'
            f'<fillColor color="{bg}"/></fill></style><data>')
SLIDE_CLOSE = '</data>'

def txt(x,y,w,h, runs, align="left", valign="top", spacing="multiple:1.4",
        wrap=True, ls=0):
    # runs: list of (text, size, color, bold)
    body = ""
    for (t,sz,col,bold) in runs:
        b = ' bold="true"' if bold else ''
        body += f'<span fontSize="{sz}" color="{col}"{b}>{esc(t)}</span>'
    return (f'<shape type="text" topLeftX="{x}" topLeftY="{y}" width="{w}" height="{h}">'
            f'<content textType="body" textAlign="{align}" verticalAlign="{valign}" '
            f'lineSpacing="{spacing}" letterSpacing="{ls}" wrap="{str(wrap).lower()}">'
            f'<p>{body}</p></content></shape>')

def multi(x,y,w,h, paras, align="left", valign="top", spacing="multiple:1.35"):
    body = "".join(f'<p>{p}</p>' for p in paras)
    return (f'<shape type="text" topLeftX="{x}" topLeftY="{y}" width="{w}" height="{h}">'
            f'<content textType="body" textAlign="{align}" verticalAlign="{valign}" '
            f'lineSpacing="{spacing}">{body}</content></shape>')

def hline(x1,y1,x2,color=LIGHTLN,width=1):
    return (f'<line startX="{x1}" startY="{y1}" endX="{x2}" endY="{y1}">'
            f'<border color="{color}" width="{width}"/></line>')

def rect(x,y,w,h,fill,border=None,bw=1,radius=8):
    b = f'<border color="{border}" width="{bw}"/>' if border else ''
    return (f'<shape type="rect" topLeftX="{x}" topLeftY="{y}" width="{w}" height="{h}" '
            f'presetHandlers="{radius}"><fill><fillColor color="{fill}"/></fill>{b}</shape>')

def header(kicker, title, n):
    s = []
    s.append(txt(60,40,500,20,[(kicker,12,RUST,False)],ls=1))
    s.append(txt(60,62,840,42,[(title,26,TEAL,True)],wrap=False))
    s.append(rect(60,112,46,4,RUST,radius=2))
    s.append(hline(116,114,900,LIGHTLN,1))
    s.append(txt(60,506,500,18,[("StreamGear · 直播间设备智能清点解决方案",10,MUTED,False)]))
    s.append(txt(860,506,40,18,[(str(n),10,MUTED,False)],align="right"))
    return "".join(s)

def note(t):
    return f'<note><content textType="body" lineSpacing="multiple:1.3"><p>{esc(t)}</p></content></note></slide>'

slides = []

# ---------- 1 cover ----------
s = [f'<slide xmlns="https://www.larkoffice.com/sml/2.0"><style><fill><fillColor color="{DARKBG}"/></fill></style><data>']
s.append(rect(60,150,60,4,RUST,radius=2))
s.append(txt(60,176,840,70,[("直播间设备智能清点解决方案",44,WHITE,True)],wrap=False))
s.append(txt(60,262,840,34,[("StreamGear · 私有化本地部署 · 拍照即识别",19,"rgba(200,214,218,1)",False)],wrap=False))
s.append(hline(60,330,300,"rgba(120,150,156,1)",1))
s.append(txt(60,350,840,24,[("手机拍照识别 · 颜色分区认领 · 三级查重 · 台账看板",14,"rgba(170,190,196,1)",False)]))
s.append(txt(60,470,840,22,[("求职作品集 · 版本 v0.3.1",13,"rgba(150,172,178,1)",False)]))
s.append('</data>')
s.append(note("开场：我做的是一套面向直播公司的设备智能清点系统，全程私有化本地部署、断网可用，下面从痛点、方案、架构到落地价值依次介绍。"))
slides.append("".join(s))

# ---------- 2 background ----------
s = [slide_open()]
s.append(header("01 · 背景 BACKGROUND","直播设备多、盘点频繁，传统方式已跟不上",2))
p1 = ("<span fontSize='15' color='"+DARK+"'>直播运营公司在多个直播间内配置大量可移动设备——摄像机、补光灯、声卡、麦克风、监视器、推流设备及各类线材配件。</span>")
p2 = ("<span fontSize='15' color='"+DARK+"'>设备数量多、型号杂、借用流转频繁；在大型活动、集中开播前，需要对各房间设备进行快速清点核对，确保设备齐全、状态正常、责任清晰。</span>")
p3 = ("<span fontSize='15' color='"+DARK+"'>传统清点以纸质表单或电子表格为主，依赖人工逐台核对、手工抄写编号，再由专人汇总；在设备与房间数量较大时，效率低、易漏、易重、难追溯。</span>")
s.append(multi(60,140,840,260,[p1,p2,p3],spacing="multiple:1.7"))
s.append(SLIDE_CLOSE); s.append(note("先讲背景：直播公司设备多、盘点频繁，而纸质或表格的人工方式在规模一大就暴露效率和准确性问题。"))
slides.append("".join(s))

# ---------- 3 pain points ----------
s = [slide_open()]
s.append(header("02 · 痛点 PAIN POINTS","盘点工作的六个典型痛点",3))
pains = [
 ("清点效率低","人工逐台核对、手工抄写，单台耗时长"),
 ("易漏盘重复","缺乏实时校验，漏盘、重复难即时发现"),
 ("编号抄写易错","编号较长，手抄出错导致账实不一致"),
 ("责任不清晰","多人同时盘点，缺少分区认领机制"),
 ("进度不透明","管理者难实时掌握各房间、人员进度"),
 ("数据分散","批次、房间、设备、认领导不到一起"),
]
cw, gap = 412, 16
x0, y0 = 60, 142
for i,(t,d) in enumerate(pains):
    col = i%2; row=i//2
    x = x0+col*(cw+gap); y = y0+row*108
    s.append(txt(x,y,40,30,[(f"0{i+1}",20,RUST,True)],wrap=False))
    s.append(txt(x+48,y-2,cw-48,26,[(t,16,TEAL,True)],wrap=False))
    s.append(txt(x+48,y+26,cw-48,40,[(d,13,MUTED,False)]))
    s.append(hline(x,y+78,x+cw-10,"rgba(222,214,202,1)",1))
s.append(SLIDE_CLOSE); s.append(note("痛点聚焦：效率低、漏盘重复、抄写错误、责任不清、进度不透明、数据分散，这六个问题是系统要解决的核心。"))
slides.append("".join(s))

# ---------- 4 solution overview ----------
s = [slide_open()]
s.append(header("03 · 方案 OVERVIEW","一套系统覆盖盘点全流程",4))
s.append(txt(60,138,840,26,[("以“拍照即识别”为入口，把识别、认领、查重、提交、台账与看板整合到同一平台",15,DARK,False)]))
feats = [
 ("拍照识别","拍照识别编号"),
 ("颜色认领","认领责任到人"),
 ("三级查重","三级查重防重"),
 ("批次房间","批次房间强删"),
 ("待办台账","异常归集台账"),
 ("看板催办","看板进度催办"),
]
cw=132; gap=9; x0=60; y=190
for i,(t,d) in enumerate(feats):
    x=x0+i*(cw+gap)
    s.append(rect(x,y,cw,96,"rgba(255,255,255,1)",border="rgba(214,206,194,1)",bw=1,radius=8))
    s.append(rect(x,y,cw,4,TEAL2,radius=0))
    s.append(txt(x,y+22,cw,24,[(t,15,TEAL,True)],align="center",wrap=False))
    s.append(txt(x,y+58,cw,30,[(d,12,MUTED,False)],align="center",wrap=False))
s.append(txt(60,310,840,24,[("H5 手机端（技术人员）与 PC 后台（管理员）共用同一套后端，数据实时一致",13,MUTED,False)]))
s.append(SLIDE_CLOSE); s.append(note("方案总览：六大能力覆盖盘点全流程，手机端和后台共用一套后端，数据实时一致。"))
slides.append("".join(s))

# ---------- 5 architecture ----------
s = [slide_open()]
s.append(txt(60,40,500,20,[("04 · 架构 ARCHITECTURE",12,RUST,False)],ls=1))
s.append(txt(60,60,840,36,[("私有化本地部署的总体架构",25,TEAL,True)],wrap=False))
s.append(rect(60,102,46,4,RUST,radius=2)); s.append(hline(116,104,900,LIGHTLN,1))
s.append(f'<img src="DemoAssetc90d0dad" topLeftX="261" topLeftY="118" width="438" height="340"/>')
s.append(txt(60,462,840,20,[("图1 系统总体架构：H5/PC → FastAPI → 业务服务 → 本地 PaddleOCR → MySQL，全部内网运行",11.5,MUTED,False)],align="center"))
s.append(SLIDE_CLOSE); s.append(note("架构：经典分层，AI 只在识别录入环节，其余是确定性业务逻辑；全部组件内网运行，数据不出内网。"))
slides.append("".join(s))

# ---------- 6 OCR ----------
s = [slide_open()]
s.append(header("05 · 功能 FEATURE","拍照智能识别：本地 OCR，三级置信度",6))
branches = [
 ("绿分支","高置信度","自动识别、直接建记录",TEAL),
 ("黄分支","中等置信度","人工确认后入库",TEAL2),
 ("橙分支","低置信度","重拍1次仍失败可手动输入",RUST),
]
cw=266; gap=21; x0=60; y=146
for i,(t,sub,d,col) in enumerate(branches):
    x=x0+i*(cw+gap)
    s.append(rect(x,y,cw,120,"rgba(255,255,255,1)",border="rgba(214,206,194,1)",radius=10))
    s.append(rect(x,y,cw,6,col,radius=0))
    s.append(txt(x,y+22,cw,28,[(t,20,col,True)],align="center",wrap=False))
    s.append(txt(x,y+58,cw,20,[(sub,12.5,MUTED,False)],align="center"))
    s.append(txt(x,y+82,cw,30,[(d,13,DARK,False)],align="center"))
s.append(hline(60,290,900,"rgba(222,214,202,1)",1))
for i,t in enumerate([
    "本地 PaddleOCR 离线识别，含文本检测、文本识别、方向分类，支持横竖方向",
    "无标签设备支持无码登记并拍照留证；识别服务启动时后台预热，完成后自动恢复",
]):
    s.append(txt(72,308+i*34,20,24,[("·",16,RUST,True)],wrap=False))
    s.append(txt(92,308+i*34,808,28,[(t,14,DARK,False)]))
s.append(SLIDE_CLOSE); s.append(note("拍照识别：本地 OCR 离线运行，按置信度分绿黄橙三级；低置信重拍一次仍失败可手动，无码设备可登记。"))
slides.append("".join(s))

# ---------- 7 claim + dedup ----------
s = [slide_open()]
s.append(header("05 · 功能 FEATURE","颜色分区认领与设备三级查重",7))
s.append(rect(60,140,408,230,"rgba(255,255,255,1)",border="rgba(214,206,194,1)",radius=10))
s.append(rect(60,140,408,6,TEAL2,radius=0))
s.append(txt(60,164,408,28,[("颜色分区认领",19,TEAL,True)],align="center",wrap=False))
for i,t in enumerate(["按颜色/区域认领房间，责任到人","避免多人重复盘点或无人负责","认领状态后台与看板实时可见","管理者据此掌握人员分工"]):
    s.append(txt(86,208+i*36,16,24,[("·",14,RUST,True)],wrap=False))
    s.append(txt(106,208+i*36,340,28,[(t,13.5,DARK,False)]))
s.append(rect(492,140,408,230,"rgba(255,255,255,1)",border="rgba(214,206,194,1)",radius=10))
s.append(rect(492,140,408,6,RUST,radius=0))
s.append(txt(492,164,408,28,[("设备三级查重",19,TEAL,True)],align="center",wrap=False))
for i,t in enumerate(["同批次内查重","跨批次查重","跨房间查重","命中重复进入待办、按规则处理"]):
    s.append(txt(518,208+i*36,30,24,[(f"0{i+1}",14,RUST,True)],wrap=False))
    s.append(txt(552,208+i*36,330,28,[(t,13.5,DARK,False)]))
s.append(SLIDE_CLOSE); s.append(note("认领解决责任到人，三级查重从源头避免重复登记，重复设备进入待办处理。"))
slides.append("".join(s))

# ---------- 8 batch & room ----------
s = [slide_open()]
s.append(header("05 · 功能 FEATURE","批次与房间管理：删除范围由操作者选择",8))
s.append(txt(60,138,840,24,[("支持集中盘点与日常盘点；房间可启用、停用，删除时先评估影响面再选择范围",14,DARK,False)]))
s.append(rect(60,178,408,210,"rgba(255,255,255,1)",border="rgba(214,206,194,1)",radius=10))
s.append(rect(60,178,408,6,TEAL2,radius=0))
s.append(txt(60,202,408,28,[("仅当前批次",19,TEAL,True)],align="center",wrap=False))
s.append(txt(80,246,368,90,[("仅清除该房间在当前批次的记录与认领，房间保留、仍启用，其他批次数据完全不受影响，适合本批次错拍、错认。",13.5,DARK,False)],align="center",spacing="multiple:1.5"))
s.append(rect(492,178,408,210,"rgba(253,246,240,1)",border="rgba(221,181,154,1)",radius=10))
s.append(rect(492,178,408,6,RUST,radius=0))
s.append(txt(492,202,408,28,[("全部历史",19,RUST,True)],align="center",wrap=False))
s.append(txt(512,246,368,90,[("清空所有批次的记录与认领并软删房间，从各端消失，之后可同名重建；软删可在数据库内恢复，不删照片。",13.5,DARK,False)],align="center",spacing="multiple:1.5"))
s.append(SLIDE_CLOSE); s.append(note("房间强删：操作者自选范围，仅当前批次保留房间，全部历史软删并可同名重建，全程可恢复、不删照片。"))
slides.append("".join(s))

# ---------- 9 todo / ledger / board ----------
s = [slide_open()]
s.append(header("05 · 功能 FEATURE","待办、台账、看板与催办",9))
items = [
 ("待办工作台","未提交、无码、重复、损坏等异常自动归集，集中跟踪处理"),
 ("设备台账","按编号跨批次返回最新记录，支持检索与长期对账"),
 ("看板","批次、房间进度可视化，完成情况一目了然，便于现场调度"),
 ("催办","对未完成项一键生成催办内容，仅生成不自动发送"),
]
cw=412; gap=16; x0=60; y0=146
for i,(t,d) in enumerate(items):
    col=i%2; row=i//2
    x=x0+col*(cw+gap); y=y0+row*118
    s.append(rect(x,y,cw,104,"rgba(255,255,255,1)",border="rgba(214,206,194,1)",radius=10))
    s.append(rect(x,y,5,104,TEAL2,radius=0))
    s.append(txt(x+24,y+16,cw-40,26,[(t,17,TEAL,True)],wrap=False))
    s.append(txt(x+24,y+46,cw-40,52,[(d,13,MUTED,False)],spacing="multiple:1.4"))
s.append(SLIDE_CLOSE); s.append(note("管理闭环：待办归集异常、台账跨批可查、看板看进度、催办只生成不发送。"))
slides.append("".join(s))

# ---------- 10 on-premise ----------
s = [slide_open()]
s.append(header("06 · 部署 DEPLOYMENT","私有化本地部署：安全、离线、可恢复",10))
s.append(rect(60,140,840,74,DARKBG,radius=10))
s.append(txt(84,156,800,44,[("全部组件部署在公司内网一台普通 PC，CPU 运行、无需 GPU，终端通过内网访问",16,WHITE,True)],valign="middle",wrap=False))
secs = [
 ("内网单机","H5/PC、后端、数据库、模型、照片全部本地"),
 ("离线可用","OCR 模型预置，运行中不联网、不触发下载"),
 ("数据安全","MySQL 与照片本地存储，数据不出内网"),
 ("备份恢复","支持数据库与文件备份，软删数据可恢复"),
]
cw=202; gap=10.6; x0=60; y=238
for i,(t,d) in enumerate(secs):
    x=x0+i*(cw+gap)
    s.append(rect(x,y,cw,150,"rgba(255,255,255,1)",border="rgba(214,206,194,1)",radius=10))
    s.append(rect(x,y,cw,5,TEAL2,radius=0))
    s.append(txt(x,y+24,cw,26,[(t,16,TEAL,True)],align="center",wrap=False))
    s.append(txt(x+14,y+60,cw-28,80,[(d,12.5,MUTED,False)],align="center",spacing="multiple:1.5"))
s.append(SLIDE_CLOSE); s.append(note("私有化是重点：内网单机、离线可用、数据不出内网、可备份恢复，满足设备资产数据安全要求。"))
slides.append("".join(s))

# ---------- 11 value table ----------
def tcell(text, fill, color, bold=False, align="center", size=11.5):
    return (f'<td><fill><fillColor color="{fill}"/></fill>'
            f'<content textType="body" fontSize="{size}" bold="{str(bold).lower()}" color="{color}" textAlign="{align}"><p>{esc(text)}</p></content></td>')

s = [slide_open()]
s.append(header("07 · 价值 VALUE","应用价值与预期成效（数值需实测）",11))
rows = [
 ("单台录入耗时","【待填/需实测】","【待填/需实测】","拍照识别 vs 手工抄写"),
 ("整体盘点耗时","【待填/需实测】","【待填/需实测】","同规模、同人数对比"),
 ("漏盘/重复率","【待填/需实测】","【待填/需实测】","三级查重后统计"),
 ("识别准确率","—","【待填/需实测】","按真实标签样本统计"),
 ("结果可追溯率","【待填/需实测】","100%（设计目标）","记录、照片、操作留痕"),
]
hdr = tcell("指标",TEAL,WHITE,True)+tcell("现状",TEAL,WHITE,True)+tcell("使用系统后",TEAL,WHITE,True)+tcell("说明",TEAL,WHITE,True)
trs = f'<tr height="34">{hdr}</tr>'
for r in rows:
    trs += ('<tr height="34">'
        + tcell(r[0],"rgba(255,255,255,1)",DARK,align="center")
        + tcell(r[1],"rgba(255,255,255,1)",MUTED)
        + tcell(r[2],"rgba(253,246,240,1)",RUST)
        + tcell(r[3],"rgba(255,255,255,1)",MUTED,align="left",size=11) + '</tr>')
table = (f'<table topLeftX="60" topLeftY="146" width="840" height="204">'
         f'<colgroup><col width="170"/><col width="180"/><col width="200"/><col width="290"/></colgroup>{trs}</table>')
s.append(table)
s.append(txt(60,370,840,24,[("说明：本方案不提供未经实测的数值，所有量化指标在真实环境测试后填写",12.5,MUTED,False)]))
s.append(SLIDE_CLOSE); s.append(note("价值页：所有数字先用占位符，绝不编造，实测后再填；可追溯率是设计目标100%。"))
slides.append("".join(s))

# ---------- 12 implementation table ----------
s = [slide_open()]
s.append(header("08 · 交付 DELIVERY","实施与交付计划",12))
rows = [
 ("环境准备","内网 PC/服务器、MySQL 与运行环境部署","可运行环境"),
 ("系统部署","部署后端、前端与本地 OCR 模型，断网验收","部署完成的系统"),
 ("数据初始化","配置房间、设备类型字典与人员分工","基础数据"),
 ("培训与试运行","操作培训、小范围试运行、问题修正","试运行报告"),
 ("正式盘点验收","正式盘点、结果核对、项目验收","验收报告与台账"),
]
hdr = tcell("阶段",TEAL,WHITE,True)+tcell("主要工作",TEAL,WHITE,True)+tcell("交付物",TEAL,WHITE,True)
trs=f'<tr height="32">{hdr}</tr>'
for r in rows:
    trs += ('<tr height="38">'
        + tcell(r[0],"rgba(255,255,255,1)",DARK)
        + tcell(r[1],"rgba(255,255,255,1)",DARK,align="left",size=11.5)
        + tcell(r[2],"rgba(255,255,255,1)",MUTED,align="left",size=11.5)+'</tr>')
table=(f'<table topLeftX="60" topLeftY="146" width="840" height="222">'
       f'<colgroup><col width="150"/><col width="440"/><col width="250"/></colgroup>{trs}</table>')
s.append(table)
s.append(txt(60,386,840,24,[("提供一键启动脚本，部署与初始化流程简单，无需专业运维",13,MUTED,False)]))
s.append(SLIDE_CLOSE); s.append(note("交付计划：环境准备、系统部署、数据初始化、培训试运行、正式验收，五步落地，一键启动降低运维门槛。"))
slides.append("".join(s))

# ---------- 13 multi-agent ----------
s = [slide_open()]
s.append(header("09 · 亮点 HIGHLIGHT","多 Agent 协作：本人独立交付完整系统",13))
flow = [
 ("需求与决策","梳理痛点与口径"),
 ("任务拆解","生成任务与提示词"),
 ("多 Agent 分工","后端前端架构分工"),
 ("编排与验收","检查联调回归验证"),
]
cw=200; gap=13; x0=60; y=158
for i,(t,d) in enumerate(flow):
    x=x0+i*(cw+gap)
    s.append(rect(x,y,cw,150,"rgba(255,255,255,1)",border="rgba(214,206,194,1)",radius=10))
    s.append(rect(x,y,cw,5,RUST,radius=0))
    s.append(txt(x,y+22,cw,26,[(f"0{i+1}",16,RUST,True)],align="center",wrap=False))
    s.append(txt(x+12,y+52,cw-24,26,[(t,15,TEAL,True)],align="center",wrap=False))
    s.append(txt(x+14,y+84,cw-28,60,[(d,12,MUTED,False)],align="center",spacing="multiple:1.5",wrap=False))
    if i<3:
        s.append(txt(x+cw+1,y+66,12,24,[("→",18,RUST,True)],align="center",wrap=False))
s.append(hline(60,340,900,"rgba(222,214,202,1)",1))
s.append(txt(60,356,840,60,[("本人承担需求分析、方案设计、任务编排、质量验收与风险控制，即使不逐行写代码，也能借助 AI 高效、完整地交付一套可用系统，对应售前/解决方案与项目交付的核心能力。",14,DARK,False)],spacing="multiple:1.6"))
s.append(SLIDE_CLOSE); s.append(note("这是我最想强调的能力：我用多 Agent 独立交付了完整系统，承担需求、编排、验收与风控，正是解决方案/交付岗位的核心。"))
slides.append("".join(s))

# ---------- 14 closing ----------
s = [f'<slide xmlns="https://www.larkoffice.com/sml/2.0"><style><fill><fillColor color="{DARKBG}"/></fill></style><data>']
s.append(rect(60,180,60,4,RUST,radius=2))
s.append(txt(60,206,840,60,[("感谢聆听",40,WHITE,True)],wrap=False))
s.append(txt(60,290,840,28,[("StreamGear · 直播间设备智能清点解决方案",17,"rgba(200,214,218,1)",False)],wrap=False))
s.append(hline(60,340,360,"rgba(120,150,156,1)",1))
s.append(txt(60,360,840,24,[("联系方式：【待填】 · 求职意向：售前 / 解决方案 / 实施交付",13.5,"rgba(170,190,196,1)",False)]))
s.append('</data>')
s.append(note("结尾：感谢聆听，表达求职意向，联系方式留占位，现场可补充。"))
slides.append("".join(s))

for i, c in enumerate(slides, 1):
    (BASE/f"slide-{i:02d}.xml").write_text(c, encoding="utf-8")
print("generated", len(slides), "slides")
