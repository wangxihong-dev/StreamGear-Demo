# -*- coding: utf-8 -*-
import pathlib
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = pathlib.Path(__file__).resolve().parent
OUT = BASE / "直播间设备智能清点解决方案.docx"
ARCH = BASE / "architecture.png"

doc = Document()

# ---------- page setup ----------
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin = sec.bottom_margin = Cm(2.5)
sec.left_margin = sec.right_margin = Cm(2.5)

def set_fonts(style, cn="宋体", en="Times New Roman", size=12, bold=False, color=None):
    style.font.name = en
    style.font.size = Pt(size)
    style.font.bold = bold
    if color: style.font.color.rgb = RGBColor(*color)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts'); rpr.append(rfonts)
    for a in ('w:asciiTheme','w:hAnsiTheme','w:eastAsiaTheme','w:cstheme'):
        if rfonts.get(qn(a)) is not None:
            del rfonts.attrib[qn(a)]
    rfonts.set(qn('w:ascii'), en); rfonts.set(qn('w:hAnsi'), en)
    rfonts.set(qn('w:eastAsia'), cn); rfonts.set(qn('w:cs'), en)

# Normal
normal = doc.styles['Normal']
set_fonts(normal, "宋体", "Times New Roman", 12)
normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_before = Pt(0)
normal.paragraph_format.space_after = Pt(0)

# Headings
set_fonts(doc.styles['Heading 1'], "黑体", "Times New Roman", 16, True, (0,0,0))
set_fonts(doc.styles['Heading 2'], "黑体", "Times New Roman", 14, True, (0,0,0))
set_fonts(doc.styles['Heading 3'], "黑体", "Times New Roman", 12, True, (0,0,0))
for name, sb, sa in [('Heading 1',14,6),('Heading 2',11,5),('Heading 3',9,4)]:
    st = doc.styles[name]
    st.paragraph_format.space_before = Pt(sb); st.paragraph_format.space_after = Pt(sa)
    st.paragraph_format.first_line_indent = Pt(0)
    st.paragraph_format.keep_with_next = True

# Title
set_fonts(doc.styles['Title'], "黑体", "Times New Roman", 26, True, (0,0,0))
doc.styles['Title'].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

# ---------- helpers ----------
def first_line_chars(p, chars=200):
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn('w:ind'))
    if ind is None:
        ind = OxmlElement('w:ind'); pPr.append(ind)
    ind.set(qn('w:firstLineChars'), str(chars))
    ind.set(qn('w:firstLine'), '480')

def body(text, indent=True):
    p = doc.add_paragraph(text)
    if indent: first_line_chars(p, 200)
    return p

def h1(t):
    p = doc.add_heading(t, level=1); return p
def h2(t):
    p = doc.add_heading(t, level=2); return p
def h3(t):
    p = doc.add_heading(t, level=3); return p

def bullet(text):
    p = doc.add_paragraph(text, style='List Bullet')
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(2)
    pPr = p._p.get_or_add_pPr()
    ind = OxmlElement('w:ind'); ind.set(qn('w:left'),'420'); ind.set(qn('w:hanging'),'210')
    pPr.append(ind)
    for r in p.runs:
        r.font.size = Pt(12); r.font.name='Times New Roman'
        r._element.rPr.rFonts.set(qn('w:eastAsia'),'宋体')
    return p

def caption(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(10)
    r = p.add_run(text); r.font.size = Pt(10.5); r.font.name='Times New Roman'
    r._element.get_or_add_rPr().append(OxmlElement('w:rFonts'))
    r._element.rPr.rFonts.set(qn('w:eastAsia'),'宋体')
    return p

def add_page_field(paragraph):
    run = paragraph.add_run()
    f1 = OxmlElement('w:fldChar'); f1.set(qn('w:fldCharType'),'begin')
    it = OxmlElement('w:instrText'); it.set(qn('xml:space'),'preserve'); it.text='PAGE'
    f2 = OxmlElement('w:fldChar'); f2.set(qn('w:fldCharType'),'end')
    run._r.append(f1); run._r.append(it); run._r.append(f2)

def add_toc(paragraph):
    run = paragraph.add_run()
    f1 = OxmlElement('w:fldChar'); f1.set(qn('w:fldCharType'),'begin')
    it = OxmlElement('w:instrText'); it.set(qn('xml:space'),'preserve')
    it.text='TOC \\o "1-2" \\h \\z \\u'
    f2 = OxmlElement('w:fldChar'); f2.set(qn('w:fldCharType'),'separate')
    t = OxmlElement('w:t'); t.text='（打开文档后请更新目录，或右键“更新域”）'
    f3 = OxmlElement('w:fldChar'); f3.set(qn('w:fldCharType'),'end')
    run._r.append(f1); run._r.append(it); run._r.append(f2); run._r.append(t); run._r.append(f3)

def set_cell(cell, text, bold=False, size=10.5, align='left', fill=None, cn='宋体'):
    cell.vertical_alignment = 1
    p = cell.paragraphs[0]
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(0); p.paragraph_format.space_before = Pt(0)
    p.alignment = {'left':WD_ALIGN_PARAGRAPH.LEFT,'center':WD_ALIGN_PARAGRAPH.CENTER,'right':WD_ALIGN_PARAGRAPH.RIGHT}[align]
    pPr=p._p.get_or_add_pPr(); ind=OxmlElement('w:ind'); ind.set(qn('w:firstLineChars'),'0'); ind.set(qn('w:firstLine'),'0'); pPr.append(ind)
    r = p.add_run(text); r.font.size=Pt(size); r.font.bold=bold; r.font.name='Times New Roman'
    r._element.get_or_add_rPr().append(OxmlElement('w:rFonts'))
    r._element.rPr.rFonts.set(qn('w:eastAsia'),cn)
    if fill:
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement('w:shd'); shd.set(qn('w:val'),'clear'); shd.set(qn('w:fill'),fill)
        tcPr.append(shd)

def make_table(headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = 1
    for i, h in enumerate(headers):
        set_cell(t.rows[0].cells[i], h, bold=True, align='center', fill='D9E2EC')
    # repeat header + no split
    trPr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement('w:tblHeader'); th.set(qn('w:val'),'true'); trPr.append(th)
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            al = 'center' if i==0 else ('right' if any(ch.isdigit() for ch in v) and len(v)<14 else 'left')
            set_cell(cells[i], v, align=al)
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr(); cs = OxmlElement('w:cantSplit'); cs.set(qn('w:val'),'true'); trPr.append(cs)
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    return t

def spacer(pts=12):
    p = doc.add_paragraph(); p.paragraph_format.space_after=Pt(pts); return p

# ---------- COVER ----------
for _ in range(4): spacer(10)
p = doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run('直播间设备智能清点解决方案'); r.font.size=Pt(34); r.font.bold=True; r.font.name='Times New Roman'
r._element.get_or_add_rPr().append(OxmlElement('w:rFonts')); r._element.rPr.rFonts.set(qn('w:eastAsia'),'黑体')
p2 = doc.add_paragraph(); p2.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p2.add_run('StreamGear · 私有化本地部署'); r.font.size=Pt(18); r.font.name='Times New Roman'
r._element.get_or_add_rPr().append(OxmlElement('w:rFonts')); r._element.rPr.rFonts.set(qn('w:eastAsia'),'楷体')
for _ in range(8): spacer(12)
for line in ['版本：v0.3.1','用途：求职作品集','部署方式：公司内网 / 本地离线运行']:
    pp=doc.add_paragraph(); pp.alignment=WD_ALIGN_PARAGRAPH.CENTER
    rr=pp.add_run(line); rr.font.size=Pt(13); rr.font.name='Times New Roman'
    rr._element.get_or_add_rPr().append(OxmlElement('w:rFonts')); rr._element.rPr.rFonts.set(qn('w:eastAsia'),'宋体')

# ---------- TOC section (static, accurate page numbers) ----------
from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
toc_sec = doc.add_section(WD_SECTION.NEW_PAGE)
tp = doc.add_paragraph(); tp.alignment=WD_ALIGN_PARAGRAPH.CENTER
rr=tp.add_run('目  录'); rr.font.size=Pt(16); rr.font.bold=True; rr.font.name='Times New Roman'
rr._element.get_or_add_rPr().append(OxmlElement('w:rFonts')); rr._element.rPr.rFonts.set(qn('w:eastAsia'),'黑体')
tp.paragraph_format.space_after=Pt(12)

TOC_ENTRIES = [
 (1,'1 项目背景与需求分析','1'),
 (2,'1.1 行业背景','1'),
 (2,'1.2 现状痛点','1'),
 (2,'1.3 建设目标','1'),
 (1,'2 解决方案总体设计','2'),
 (2,'2.1 总体架构','2'),
 (2,'2.2 设计原则','2'),
 (2,'2.3 核心业务流程','3'),
 (1,'3 核心功能方案','3'),
 (2,'3.1 拍照智能识别','3'),
 (2,'3.2 颜色分区认领','3'),
 (2,'3.3 设备三级查重','4'),
 (2,'3.4 批次与房间管理','4'),
 (2,'3.5 待办工作台','4'),
 (2,'3.6 设备台账','4'),
 (2,'3.7 看板与催办','4'),
 (2,'3.8 批次地图','5'),
 (1,'4 私有化本地部署方案','5'),
 (2,'4.1 部署架构','5'),
 (2,'4.2 硬件与软件要求','5'),
 (2,'4.3 数据安全与备份恢复','5'),
 (2,'4.4 离线与断网运行','5'),
 (1,'5 应用价值与预期成效','6'),
 (1,'6 实施与交付计划','6'),
 (1,'7 项目交付方式说明','6'),
 (1,'8 结语','7'),
]
for lvl, title, pg in TOC_ENTRIES:
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.15; pf.space_after = Pt(3); pf.space_before = Pt(0)
    if lvl == 2: pf.left_indent = Cm(0.7)
    pf.tab_stops.add_tab_stop(Cm(16.0), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    r = p.add_run(title + '\t' + pg)
    r.font.size = Pt(12 if lvl==1 else 11.5)
    r.font.bold = (lvl==1)
    r.font.name = 'Times New Roman'
    r._element.get_or_add_rPr().append(OxmlElement('w:rFonts'))
    r._element.rPr.rFonts.set(qn('w:eastAsia'),'黑体' if lvl==1 else '宋体')

# ---------- BODY section (page numbers restart) ----------
body_sec = doc.add_section(WD_SECTION.NEW_PAGE)
body_sec.footer.is_linked_to_previous = False
fp = body_sec.footer.paragraphs[0]; fp.alignment=WD_ALIGN_PARAGRAPH.CENTER
add_page_field(fp)
# restart numbering
sectPr = body_sec._sectPr
pg = OxmlElement('w:pgNumType'); pg.set(qn('w:start'),'1'); sectPr.append(pg)

# ===== 1 =====
h1('1 项目背景与需求分析')
h2('1.1 行业背景')
body('随着直播与短视频行业的快速发展，直播运营公司通常在多个直播间内配置大量可移动设备，如摄像机、补光灯、声卡、麦克风、监视器、推流设备及各类线材配件。设备数量多、型号杂、借用流转频繁，且在大型活动、集中开播前需要对各直播间设备进行快速清点与核对，以确保设备齐全、状态正常、责任清晰。')
body('传统的清点方式以纸质表单或电子表格为主，依赖人工逐台核对、手工抄写编号，再由专人汇总。这种方式在设备与房间数量较大时，普遍存在效率低、易漏盘、易重复、责任不清和事后难以追溯等问题，已难以满足高频、可追溯的盘点管理要求。')
h2('1.2 现状痛点')
for t in [
    '清点效率低：人工逐台核对、手工抄写编号，单台耗时长，集中盘点时人力投入大；',
    '易漏盘、易重复：纸质或表格记录缺乏实时校验，漏盘、重复登记难以即时发现；',
    '编号抄写易错：设备编号较长，人工抄写容易出错，造成台账与实物不一致；',
    '责任不清晰：多个技术人员同时盘点时，缺少明确的分区认领机制，问题难以定位到人；',
    '进度不透明：管理者无法实时掌握各房间、各人员的盘点进度，需反复口头询问；',
    '数据分散难追溯：批次、房间、设备、认领导不到一起，历史盘点结果难以快速检索与对账。',
]: bullet(t)
h2('1.3 建设目标')
body('本方案旨在建设一套面向直播公司的设备智能清点系统，以“拍照即识别”为入口，将设备识别、分区认领、查重校验、清点提交、台账与看板等环节整合到同一平台，实现以下目标：')
for t in ['录入快：手机拍照自动识别设备编号，减少手工抄写；',
          '责任清：按颜色/区域认领房间，盘点责任到人；',
          '数据准：自动三级查重，重复、漏盘及时提示；',
          '进度明：看板与待办实时呈现盘点进度与异常；',
          '可追溯：设备台账跨批次保留，历史记录可检索；',
          '更安全：私有化本地部署，数据不出内网、可备份恢复。']:
    bullet(t)

# ===== 2 =====
h1('2 解决方案总体设计')
h2('2.1 总体架构')
body('系统采用经典分层架构，自下而上分为运行环境、数据层、识别引擎层、业务服务层、接入层与终端层。H5 手机端与 PC 管理后台共用同一套后端服务，识别引擎采用本地 PaddleOCR 离线运行，数据存储于本地 MySQL 与文件系统。总体架构如图1所示。')
pic_p = doc.add_paragraph(); pic_p.alignment=WD_ALIGN_PARAGRAPH.CENTER
pic_p.paragraph_format.space_before=Pt(6); pic_p.paragraph_format.space_after=Pt(2)
run = pic_p.add_run()
run.add_picture(str(ARCH), width=Cm(15.8))
caption('图1 StreamGear 直播间设备智能清点系统总体架构图')
h2('2.2 设计原则')
for t in ['实用优先：围绕真实盘点流程设计，功能贴合现场操作，降低使用门槛；',
          '离线安全：核心识别与数据存储均在本地完成，不依赖公网；',
          '可追溯：所有识别、认领、提交、删除操作均留痕，支持历史检索；',
          '可扩展：设备类型、房间、批次可灵活配置，便于后续扩展；',
          '易部署：提供一键启动脚本，普通 PC 即可运行，无需专业运维。']:
    bullet(t)
h2('2.3 核心业务流程')
body('一次完整盘点的业务流程为：管理员创建盘点批次并配置房间与批次地图；技术人员在 H5 端按颜色/区域认领房间；进入房间后对设备标签拍照，系统本地识别编号并按置信度给出绿、黄、橙三级反馈；识别结果自动进行三级查重，重复设备进入待处理；技术人员完成房间内全部设备后提交清点；系统将结果汇总至待办、台账与看板，管理者可查看整体进度并对未完成项进行催办。')

# ===== 3 =====
h1('3 核心功能方案')
h2('3.1 拍照智能识别')
body('技术人员在 H5 端对设备标签拍照，系统调用本地 PaddleOCR 引擎识别标签编号，包含文本检测、文本识别与方向分类三个模型，支持标签横向、竖向等多种方向。识别结果按置信度分为三级：')
for t in ['绿分支（高置信度）：自动识别并直接建立设备记录，无需人工干预；',
          '黄分支（中等置信度）：识别结果需人工确认后入库；',
          '橙分支（低置信度）：引导重新拍照；重拍 1 次仍无法识别时，可手动输入编号，系统仍保留标签照片并完整记录；',
          '无码设备：对无标签或无法识别的设备，支持无码登记并拍照留证。']:
    bullet(t)
body('识别服务在系统启动时于后台完成模型预热，预热期间上传会提示“识别服务启动中”，预热完成后自动恢复，不影响正常使用。')
h2('3.2 颜色分区认领')
body('系统支持按颜色或区域对房间进行认领，技术人员认领后即对该房间的盘点结果负责，避免多人重复盘点或出现无人负责的房间。认领状态在后台与看板中实时可见，管理者可据此掌握人员分工。')
h2('3.3 设备三级查重')
body('系统对识别到的设备编号自动进行三级查重：同批次内查重、跨批次查重与跨房间查重。命中重复的设备会被标记并进入待办，由责任人按规则处理（如修改编号、标记为已解决），从源头避免重复登记与台账错误。')
h2('3.4 批次与房间管理')
body('系统支持集中盘点与日常盘点两类批次，并对房间实行全生命周期管理：房间可启用、停用；删除房间时，系统会先评估该房间的清点记录与认领情况，并由操作者选择删除范围。')
for t in ['仅当前批次：仅清除该房间在当前批次的记录与认领，房间保留、其他批次数据不受影响，适用于本批次错拍、错认的场景；',
          '全部历史：清除该房间所有批次的记录与认领并将其软删除，房间从各端列表中消失，之后可使用同名重建；',
          '空房间：无任何记录与认领时可直接删除。']:
    bullet(t)
body('删除采用软删除方式，可在数据库内恢复，且不删除照片文件；任一步骤失败时整体回滚，保证数据一致。')
h2('3.5 待办工作台')
body('系统将未提交房间、无码设备、重复设备、损坏设备等异常自动归集为待办事项，按类别呈现给责任人与管理者，使问题集中、清晰、可跟踪，避免异常被遗漏。')
h2('3.6 设备台账')
body('系统按设备编号建立统一台账，跨批次返回该设备的最新有效记录，支持按编号、房间、状态等条件检索，便于设备资产的长期管理与对账。')
h2('3.7 看板与催办')
body('看板以可视化方式呈现各批次、各房间的盘点进度与完成情况；对未按时完成的房间，系统支持一键生成催办内容，由管理员复制后发送（系统仅生成催办内容，不自动对外发送）。')
h2('3.8 批次地图')
body('系统支持为批次上传房间布局地图，便于在盘点时直观查看房间位置；删除地图后，系统直接返回剩余地图列表并即时刷新，无需重新加载。')

# ===== 4 =====
h1('4 私有化本地部署方案')
h2('4.1 部署架构')
body('系统全部组件部署在公司内网，可在一台普通 PC 或内网服务器上运行，包含 MySQL 数据库、FastAPI 后端服务、H5 与 PC 前端（通过浏览器访问）、本地 PaddleOCR 模型以及本地照片存储。终端通过内网地址访问，无需连接互联网。')
h2('4.2 硬件与软件要求')
make_table(
    ['项目','要求（参考值，可按实际规模调整）'],
    [['运行方式','公司内网单机 / 普通 PC，CPU 运行，无需 GPU'],
     ['操作系统','Windows（亦可适配 Linux）'],
     ['数据库','MySQL 8（本地实例）'],
     ['运行环境','Python 3.10+ 及依赖（虚拟环境）'],
     ['识别模型','本地 PaddleOCR 检测/识别/方向模型，预置在本地'],
     ['浏览器','Chrome / Edge 等现代浏览器'],
     ['存储','照片与数据库本地存储，容量按设备规模预留']],
    widths=[4.5,11.0])
caption('表1 私有化本地部署软硬件要求（参考）')
h2('4.3 数据安全与备份恢复')
body('设备编号、盘点记录、房间与认领等结构化数据存储于本地 MySQL，标签照片、缩略图、损坏照与批次地图存储于本地文件系统，均不经过公网。系统支持对数据库与文件目录进行定期备份；房间等关键数据采用软删除，可在数据库内恢复，避免误操作造成数据丢失。')
h2('4.4 离线与断网运行')
body('OCR 模型在部署时一次性预置到本地，系统运行过程中不触发公网下载、不依赖在线识别服务。完成部署后，即使内网断开互联网连接，拍照识别、认领、查重、提交、台账与看板等全部功能仍可正常使用，满足数据安全与现场连续作业要求。')

# ===== 5 =====
h1('5 应用价值与预期成效')
body('系统投入使用后，预期在盘点效率、数据准确性与可追溯性等方面带来改善。以下量化指标需在实际环境中测试与统计后填写，本方案不提供未经实测的数值。')
make_table(
    ['指标','现状','使用系统后','说明'],
    [['单台设备录入耗时','【待填/需实测】','【待填/需实测】','拍照识别 vs 手工抄写'],
     ['整体盘点耗时','【待填/需实测】','【待填/需实测】','同规模、同人数对比'],
     ['漏盘/重复率','【待填/需实测】','【待填/需实测】','以三级查重后统计'],
     ['识别准确率','—','【待填/需实测】','按真实标签样本统计'],
     ['结果可追溯率','【待填/需实测】','100%（设计目标）','记录、照片、操作留痕'],
     ['盘点人力投入','【待填/需实测】','【待填/需实测】','集中盘点场景']],
    widths=[3.6,3.7,3.7,4.5])
caption('表2 预期成效指标（数值需实测后填写，当前为占位）')

# ===== 6 =====
h1('6 实施与交付计划')
body('系统提供一键启动脚本，部署与初始化流程简单，典型实施过程如下：')
make_table(
    ['阶段','主要工作','交付物'],
    [['环境准备','内网 PC/服务器准备、MySQL 与运行环境部署','可运行环境'],
     ['系统部署','部署后端、前端与本地 OCR 模型，断网验收','部署完成的系统'],
     ['数据初始化','配置房间、设备类型字典与人员分工','基础数据'],
     ['培训与试运行','操作培训、小范围试运行、问题修正','试运行报告'],
     ['正式盘点与验收','正式盘点、结果核对、项目验收','验收报告与台账']],
    widths=[3.4,8.1,4.0])
caption('表3 实施与交付计划')

# ===== 7 =====
h1('7 项目交付方式说明')
body('本系统由本人独立完成需求设计与项目管理，并采用多 Agent 协作的方式完成代码与文档交付，体现了在 AI 时代组织和交付软件项目的工程化能力。')
for t in ['需求与决策：由本人梳理业务痛点、明确功能口径与部署要求，并对关键方案进行拍板；',
          '任务拆解：由主 Agent 依据需求生成结构化的任务拆解与工程师提示词；',
          '多 Agent 分工：分别安排后端、前端、架构文档等不同 Agent 按提示词完成各自任务；',
          '编排与验收：由主 Agent 对子 Agent 的交付物进行检查、联调与回归验证，本人负责最终审核；',
          '完整交付：最终形成可运行的系统、设计文档以及本套售前方案材料。']:
    bullet(t)
body('在这一过程中，本人承担了需求分析、方案设计、任务编排、质量验收与风险控制等职责，对应了售前/解决方案与项目交付岗位所需的核心能力，即使不逐行编写代码，也能够借助 AI 工具高效、完整地交付一套可用的业务系统。')

# ===== 8 =====
h1('8 结语')
body('StreamGear 直播间设备智能清点系统以拍照即识别为入口，将设备识别、分区认领、查重、台账与看板整合为一体，并采用私有化本地部署，在保证数据安全的同时显著提升盘点工作的规范性与可追溯性。系统功能贴合直播公司设备盘点的真实场景，部署简单、离线可用，具备良好的落地与推广价值。')

doc.save(str(OUT))
print("DOCX saved:", OUT)
