# -*- coding: utf-8 -*-
"""StreamGear 新手使用说明书生成脚本 v3（python-docx，一次性生成）
v3 变更：适用 v0.4；条码优先与十位数字局部识别、独立主机拍照、
三类清单导出；移除房间颜色分区、批次地图及独立无码导出。"""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HEI = '黑体'
SONG = '宋体'
WEST = 'Times New Roman'
BLACK = RGBColor(0, 0, 0)
GRAY = 'F2F2F2'
from pathlib import Path
HERE = Path(__file__).resolve().parent
OUT = HERE / '使用手册.docx'
SHOT_LOGIN = str(HERE / 'shots/admin_login.png')
SHOT_H5 = str(HERE / 'shots/h5_welcome.png')


def set_font(run, east=SONG, size=12, bold=False, color=BLACK):
    run.font.name = WEST
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.insert(0, rFonts)
    rFonts.set(qn('w:eastAsia'), east)
    rFonts.set(qn('w:ascii'), WEST)
    rFonts.set(qn('w:hAnsi'), WEST)


def setup_styles(doc):
    normal = doc.styles['Normal']
    normal.font.name = WEST
    normal.font.size = Pt(12)
    normal.font.color.rgb = BLACK
    rPr = normal.element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.insert(0, rFonts)
    rFonts.set(qn('w:eastAsia'), SONG)
    pf = normal.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(4)

    for name, size, sb, sa in (('Heading 1', 14, 10, 5), ('Heading 2', 12, 8, 4)):
        st = doc.styles[name]
        st.font.name = WEST
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = BLACK
        rPr = st.element.get_or_add_rPr()
        rFonts = rPr.find(qn('w:rFonts'))
        if rFonts is None:
            rFonts = OxmlElement('w:rFonts')
            rPr.insert(0, rFonts)
        rFonts.set(qn('w:eastAsia'), HEI)
        pf = st.paragraph_format
        pf.space_before = Pt(sb)
        pf.space_after = Pt(sa)
        pf.keep_with_next = True

    # 打开文档时提示更新域，保证目录自动生成
    settings = doc.settings.element
    uf = OxmlElement('w:updateFields')
    uf.set(qn('w:val'), 'true')
    settings.append(uf)


def setup_page(doc):
    sec = doc.sections[0]
    sec.page_width = Cm(21)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.5)
    sec.bottom_margin = Cm(2.5)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.5)
    footer = sec.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fld = OxmlElement('w:fldSimple')
    fld.set(qn('w:instr'), 'PAGE')
    r = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    sz = OxmlElement('w:sz')
    sz.set(qn('w:val'), '21')
    szCs = OxmlElement('w:szCs')
    szCs.set(qn('w:val'), '21')
    rPr.append(sz)
    rPr.append(szCs)
    r.append(rPr)
    t = OxmlElement('w:t')
    t.text = '1'
    r.append(t)
    fld.append(r)
    p._p.append(fld)


def add_title(doc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run('StreamGear 直播间设备智能清点系统')
    set_font(run, east=HEI, size=18, bold=True)
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_after = Pt(8)
    run2 = p2.add_run('新手使用说明书')
    set_font(run2, east=HEI, size=16, bold=True)
    p3 = doc.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p3.paragraph_format.space_after = Pt(14)
    run3 = p3.add_run('适用版本 v0.4　　面向首次使用者　　2026 年 11 月')
    set_font(run3, size=10.5)


def add_h1(doc, text):
    p = doc.add_paragraph(style='Heading 1')
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run(text)
    set_font(run, east=HEI, size=14, bold=True)


def add_h2(doc, text):
    p = doc.add_paragraph(style='Heading 2')
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run(text)
    set_font(run, east=HEI, size=12, bold=True)


def body(doc, text, indent=True):
    p = doc.add_paragraph()
    if indent:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.first_line_indent = Pt(24)
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run(text)
    set_font(run, size=12)


def page_break(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run()
    run.add_break(WD_BREAK.PAGE)


def add_caption(doc, text, keep_next=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = keep_next
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run(text)
    set_font(run, size=10.5)


def add_figure(doc, img, caption, width_cm):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run()
    run.add_picture(img, width=Cm(width_cm))
    add_caption(doc, caption, keep_next=False)


def add_toc(doc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run('目　录')
    set_font(run, east=HEI, size=14, bold=True)
    fp = doc.add_paragraph()
    fp.paragraph_format.first_line_indent = Pt(0)
    fp.paragraph_format.line_spacing = 1.0
    r1 = fp.add_run()
    f1 = OxmlElement('w:fldChar')
    f1.set(qn('w:fldCharType'), 'begin')
    f1.set(qn('w:dirty'), 'true')
    r1._r.append(f1)
    r2 = fp.add_run()
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = 'TOC \\o "1-2" \\h \\z \\u'
    r2._r.append(instr)
    r3 = fp.add_run()
    f2 = OxmlElement('w:fldChar')
    f2.set(qn('w:fldCharType'), 'separate')
    r3._r.append(f2)
    r4 = fp.add_run('打开文档后目录将自动生成；若为空，请在此处右键选择「更新域」。')
    set_font(r4, size=10.5)
    r5 = fp.add_run()
    f3 = OxmlElement('w:fldChar')
    f3.set(qn('w:fldCharType'), 'end')
    r5._r.append(f3)


def tbl_insert(tblPr, el):
    look = tblPr.find(qn('w:tblLook'))
    if look is not None:
        tblPr.insert(list(tblPr).index(look), el)
    else:
        tblPr.append(el)


def style_table(table, widths):
    table.autofit = False
    tblPr = table._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for tag, sz in (('top', '8'), ('left', '8'), ('bottom', '8'), ('right', '8'),
                    ('insideH', '4'), ('insideV', '4')):
        el = OxmlElement('w:' + tag)
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), sz)
        el.set(qn('w:color'), '000000')
        borders.append(el)
    tbl_insert(tblPr, borders)
    layout = OxmlElement('w:tblLayout')
    layout.set(qn('w:type'), 'fixed')
    tbl_insert(tblPr, layout)
    mar = OxmlElement('w:tblCellMar')
    for tag, val in (('left', '108'), ('right', '108'), ('top', '45'), ('bottom', '45')):
        el = OxmlElement('w:' + tag)
        el.set(qn('w:w'), val)
        el.set(qn('w:type'), 'dxa')
        mar.append(el)
    tbl_insert(tblPr, mar)
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        cant = OxmlElement('w:cantSplit')
        trPr.append(cant)
        for i, cell in enumerate(row.cells):
            cell.width = Cm(widths[i])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def shade_cell(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:fill'), GRAY)
    tcPr.append(shd)


def fill_cell(cell, text, align, bold=False):
    p = cell.paragraphs[0]
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.left_indent = Pt(0)
    pf.right_indent = Pt(0)
    pf.line_spacing = 1.0
    pf.space_before = Pt(1)
    pf.space_after = Pt(1)
    run = p.add_run(text)
    set_font(run, size=10.5, bold=bold)


def add_table(doc, caption, headers, rows, widths, center_cols=()):
    add_caption(doc, caption)
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = 'Table Grid'
    style_table(table, widths)
    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        shade_cell(cell)
        fill_cell(cell, h, WD_ALIGN_PARAGRAPH.CENTER, bold=True)
    trPr = table.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement('w:tblHeader')
    trPr.append(th)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            align = WD_ALIGN_PARAGRAPH.CENTER if j in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            fill_cell(table.rows[i + 1].cells[j], val, align)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def main():
    doc = Document()
    setup_styles(doc)
    setup_page(doc)
    add_title(doc)

    # ===== 标题页：关键信息速览 =====
    add_table(doc, '表 1　关键信息速览（先看这张表）', ['项目', '内容'],
              [['H5 清点页面（本机打开）', 'http://localhost:5173/h5/'],
               ['H5 清点页面（手机打开）', 'http://192.0.2.10:5173/h5/（IP 查法见 2.2 节）'],
               ['PC 管理后台', 'http://localhost:5173/admin/'],
               ['后台口令', 'change_me_admin（仅后台需要，H5 无口令）'],
               ['一键启动', '桌面「启动StreamGear.bat」，三个窗口就绪判据见 2.1 节'],
               ['照片限制', '单张不超过 12MB，仅支持 jpg / jpeg / png'],
               ['遇到问题', '先查第 7 章「常见问题与处理」']],
              [4.6, 11.4])

    # ===== 目录页 =====
    page_break(doc)
    add_toc(doc)

    # ===== 正文 =====
    page_break(doc)

    # 1 系统简介
    add_h1(doc, '1. 系统是做什么的')
    body(doc, 'StreamGear 是一套直播间设备智能清点系统。现场人员用手机对设备资产标签拍照，系统优先读取条形码；条码不可读时，只识别条码下方局部区域的十位数字资产编号。识别结果用不同颜色提示：识别成功且无冲突的直接入库；识别不确定的需要人工确认；识别失败的可先重拍，仍失败可手动输入编号；没有标签的设备可走无码登记。主机使用独立拍照入口，只做完整性校验，不生成资产编码记录。管理员在 PC 后台完成批次管理、进度看板、待办处理、记录台账，以及盘点表、重复编码清单、损坏清单三类导出。')
    body(doc, '系统有两个入口：H5 清点页面（localhost:5173/h5/）供现场人员使用，无需登录，进入后选择身份并填写姓名；PC 管理后台（localhost:5173/admin/）供管理员使用，凭口令登录。两个地址都由前端服务（端口 5173）提供，页面里的接口请求会自动转发给后端服务（端口 8000），使用时不需要额外配置。')
    body(doc, '本说明书面向第一次接触本系统的使用者。时间紧张可先按第 3 章「5 分钟跑通一遍」动手，再按第 4、5 章熟悉各页面；开发联调需要接口清单时查第 6 章；遇到问题先查第 7 章。')

    # 2 使用前的准备
    add_h1(doc, '2. 使用前的准备')
    add_h2(doc, '2.1 启动系统')
    body(doc, '双击桌面的「启动StreamGear.bat」，主控脚本会依次启动三个服务，各自弹出一个窗口。每个窗口出现下表中的字样即表示对应服务就绪：')
    add_table(doc, '表 2　三个服务窗口的就绪判据', ['窗口', '看到什么字样算就绪'],
              [['数据库窗口（标题 StreamGear-1-MySQL）', 'ready for connections'],
               ['后端窗口（标题 StreamGear-2-Backend）', 'Uvicorn running on http://0.0.0.0:8000'],
               ['前端窗口（标题 StreamGear-3-Frontend）', 'Local: http://localhost:5173/（随后会自动弹出 H5 欢迎页）']],
              [8.4, 7.6])
    body(doc, '脚本具备幂等性：已经在运行的服务会自动跳过，因此重复双击不会报错。PC 后台地址不会自动打开，需要手动在浏览器输入。三个窗口在系统使用期间请保持打开。')
    body(doc, '注意：后端首次启动时识别引擎需要预热加载 OCR 模型，期间上传照片会提示「识别服务启动中，请稍候重试」，属于正常现象，稍等片刻即可；预热完成前不影响其他任何功能的使用。')
    add_h2(doc, '2.2 手机怎么连（局域网访问）')
    body(doc, '清点工作的主要工具是手机，需要让手机访问到电脑上运行的前端页面。前提：手机与电脑连接同一个 WiFi。')
    body(doc, '第 1 步　查电脑 IP：在电脑按 Win+R 输入 cmd 回车，运行 ipconfig，找到「无线局域网适配器 WLAN」下的 IPv4 地址（当前这台机器为 192.0.2.10）。', indent=False)
    body(doc, '第 2 步　手机浏览器打开 http://192.0.2.10:5173/h5/（把 IP 换成你第 1 步查到的地址），即可看到与电脑上相同的 H5 欢迎页。', indent=False)
    body(doc, '第 3 步　首次用手机访问时，电脑可能弹出 Windows 防火墙确认框，勾选「允许访问」即可。', indent=False)
    body(doc, '两点说明：localhost 只代表「这台电脑自己」，手机上不能输 localhost，必须输电脑的 IP；电脑更换网络或路由器重新分配后 IP 会变化，手机打不开时先在电脑重新运行 ipconfig 核对一次。')
    add_h2(doc, '2.3 停止与重启')
    body(doc, '三个服务窗口保持打开即代表系统在运行；直接关闭某个窗口就停止了对应服务。电脑重启后重新双击桌面的启动脚本即可。')

    # 3 五分钟跑通一遍
    add_h1(doc, '3. 5 分钟跑通一遍')
    body(doc, '下面用一个房间、一条记录，把系统主流程完整走一遍。演练产生的数据与真实数据一致，结束后可按第 7 步的说明清理。')
    body(doc, '第 1 步　启动系统：双击桌面启动脚本，按表 2 等三个窗口就绪。成功标志：浏览器自动弹出 H5 欢迎页。', indent=False)
    body(doc, '第 2 步　进入后台：新开一个浏览器标签，输入 http://localhost:5173/admin/，在登录页输入口令 change_me_admin 登录。成功标志：看到「进度看板」页面。', indent=False)
    body(doc, '第 3 步　确认批次：进入「批次管理」，确认列表中存在今天的集中盘点批次；没有就点新建。成功标志：批次列表里能看到今天日期的批次。', indent=False)
    body(doc, '第 4 步　进入 H5：手机（按 2.2 节）或电脑浏览器打开 H5，选择「技术人员」并填写姓名。成功标志：进入「集中盘点」页面。', indent=False)
    body(doc, '第 5 步　认领房间：在「认领房间」页勾选一间房间并提交认领。成功标志：该房间出现在我的认领列表中。', indent=False)
    body(doc, '第 6 步　拍一台设备：进入该房间，对真实设备标签拍照上传；没有标签可改走无码登记。系统先尝试条形码，失败后回退到条码下方的十位数字局部识别。成功标志：页面出现一条带结果提示的记录，按提示处理即可。', indent=False)
    body(doc, '如房间有主机，使用房间清点页独立的「主机」拍照区域，完整拍摄条形码图形和序列号区域。主机照片不识别、不生成资产编码；校验不通过时按提示重拍。', indent=False)
    body(doc, '第 7 步　后台核对：回到后台「记录总览」，筛选刚才的房间。成功标志：能看到第 6 步生成的那条记录。', indent=False)
    body(doc, '到这里核心链路已经跑通。清理演练数据：练习记录可在「记录总览」删除；不想留下房间认领，可在「进度看板」把该房间改派给真实使用人员。')

    # 4 PC 后台
    add_h1(doc, '4. PC 管理后台（管理员）')
    add_h2(doc, '4.1 登录与口令')
    body(doc, '浏览器打开 http://localhost:5173/admin/，在登录页输入口令即可，没有用户名。登录页样式如图 1。')
    add_figure(doc, SHOT_LOGIN, '图 1　后台登录页（输入口令后点登录）', 13.5)
    body(doc, '当前口令：change_me_admin', indent=False)
    body(doc, '登录成功后系统会写入有效期 12 小时的登录凭证（HttpOnly Cookie），到期后自动跳回登录页，重新输入口令即可。口令配置位于后端代码 C:\\Users\\Demo\\Desktop\\StreamGear\\backend\\app\\core\\config.py，正式使用前建议改成自己的口令，改完重启后端生效。')
    add_h2(doc, '4.2 后台页面一览')
    add_table(doc, '表 3　后台八个页面', ['页面', '用途'],
              [['进度看板', '当前批次的整体进度：房间提交状态与各项统计，可按楼层、认领人筛选'],
               ['批次管理', '创建、关闭、重新打开、删除批次'],
               ['待办工作台', '集中处理未处理项与待补录记录，支持催办'],
               ['记录总览', '全部设备记录的查询、编辑、补录与删除'],
               ['房间管理', '房间的新增、编辑、启用停用、批量停用与删除（含删除范围选择）'],
               ['房间详情', '单个房间的记录明细'],
               ['资产类型字典', '设备类型的增改、停用与合并'],
               ['导出', '三类清单下载：按房间盘点表（有码/无码/主机同表）、重复编码清单、损坏清单']],
              [3.2, 12.8])
    add_h2(doc, '4.3 常用操作要点')
    body(doc, '建批次：当天集中盘点批次可在后台「批次管理」手动创建，也可由 H5 技术人员首次进入时一键创建；同一日期同一类型只会存在一个批次，重复创建会提示已存在。', indent=False)
    body(doc, '批次只读：批次关闭后为只读状态，写操作会被拦截；需要继续操作时先执行「重新打开批次」。', indent=False)
    body(doc, '删除房间：删除已有记录或认领历史的房间时，系统会弹出删除范围确认，按需选择「仅当前批次」或「全部历史」二选一并确认后完成级联删除；不想删除数据时改用停用。', indent=False)
    body(doc, '删除批次：删除非空批次需要二次确认，提示会列出设备记录、认领和主机照片数量；勾选强制删除会连同该批次相关数据一并删除，请谨慎操作。', indent=False)

    # 5 H5
    add_h1(doc, '5. H5 移动端（现场清点）')
    add_h2(doc, '5.1 进入与身份')
    body(doc, 'H5 为手机端页面，手机浏览器（访问方式见 2.2）或 PC 浏览器均可打开。进入欢迎页（图 2）后选择身份并填写姓名：技术人员（tech）参与集中盘点，店长（store_manager）负责日常房间。H5 无口令；姓名用于认领归属与群消息署名，请如实填写。')
    add_figure(doc, SHOT_H5, '图 2　H5 欢迎页（选择身份后进入对应页面）', 6.5)
    add_h2(doc, '5.2 拍照结果速查（四种颜色）')
    body(doc, '拍照上传后，系统按下表四种结果处理，现场人员按颜色对应动作即可：')
    add_table(doc, '表 4　拍照识别结果速查', ['结果', '含义', '该怎么做'],
              [['绿色', '编号识别清晰、无冲突', '无需操作，记录已入库'],
               ['黄色', '识别到了候选编号，但置信度不高或不同条码变体结果不一致', '核对弹出的编号：无误点确认；有误改正后再确认'],
               ['橙色', '识别失败', '先重拍一次；仍失败点「手动输入」填入编号'],
               ['无码（灰色）', '设备没有资产标签', '走无码登记，拍摄设备照片并选择类型、填写名称']],
              [2.6, 6.4, 7.0])
    add_h2(doc, '5.3 技术人员标准流程')
    body(doc, '第 1 步：在欢迎页选择「技术人员」并填写姓名。', indent=False)
    body(doc, '第 2 步：进入「集中盘点」页确认当天批次；若当天批次尚未创建，系统会自动创建。', indent=False)
    body(doc, '第 3 步：在「认领房间」页勾选自己负责的房间并提交认领；已被他人认领的房间会置灰。', indent=False)
    body(doc, '第 4 步：进入「房间清点」页，对每台设备的资产标签拍照上传。系统先检测并读取条形码，低置信时使用旋转、缩放、灰度/二值化等有效变体重试；变体结果一致进入绿分支，结果不一致进入黄分支人工确认。条码不可读时才回退局部 OCR，且只接受连续十位数字。四种结果按表 4 处理，同一批次同一房间同一编号重复上传会被硬拦截。', indent=False)
    body(doc, '主机拍照：使用与普通设备分开的「主机」区域，完整拍摄条形码图形和序列号区域。系统只检查完整性与清晰度，不识别主机编码；通过后照片关联当前批次和房间，并进入该房间盘点表的「主机」区域。', indent=False)
    body(doc, '第 5 步：离场前在本房间记录列表自查漏拍，确认后提交房间，预览群消息并发送到飞书群；发送失败不影响本地记录，可复制文本手动发送。', indent=False)
    body(doc, '当天误拍的记录可直接删除；隔天后 H5 不再允许修改，需要管理员在后台「记录总览」补录。发现设备损坏时，在该设备记录上标记损坏并填写损坏描述、拍摄损坏照片，标记可随时取消。')
    add_h2(doc, '5.4 店长日常清点')
    body(doc, '店长在欢迎页选择「店长」并填写姓名，进入「我的房间」查看长期负责的房间并逐间清点。店长上传不涉及批次概念，系统自动把记录归入当天批次。')

    # 6 API
    add_h1(doc, '6. API 接口清单')
    body(doc, '本节供开发联调或系统对接时查阅，日常页面操作不需要理解接口。以下接口路径均省略统一前缀 /api/v1，实际调用时需补全。')
    add_h2(doc, '6.1 调用约定')
    body(doc, '直接调用后端使用 http://127.0.0.1:8000/api/v1/...；从浏览器页面调用走前端同源地址 http://localhost:5173/api/v1/...，由前端代理转发到后端。', indent=False)
    body(doc, '所有接口返回统一结构 {code, message, data}，code 为 0 表示成功，非 0 为业务错误码，常见取值见表 7。', indent=False)
    body(doc, '照片上传一律使用 multipart/form-data，单张不超过 12MB，仅支持 jpg、jpeg、png。', indent=False)
    body(doc, '凡路径含 /admin/ 的接口（登录接口本身除外）必须先调用登录接口获得 HttpOnly Cookie（admin_token），凭证有效期 12 小时；未登录调用返回 401、4010。', indent=False)
    body(doc, '完整的字段定义与请求响应示例见 C:\\Users\\Demo\\Desktop\\StreamGear\\docs\\api-contract.md。', indent=False)
    add_h2(doc, '6.2 核心业务接口（H5 与共用）')
    add_table(doc, '表 5　核心业务接口（含对应页面）', ['接口', '用途', '对应页面'],
              [['POST /batches/full-zone/today', '一键创建当天集中盘点批次（幂等）', 'H5 集中盘点'],
               ['GET /batches/current', '查询当前进行中的批次', 'H5 集中盘点 / 后台进度看板'],
               ['GET /batches/{batch_id}', '批次详情', 'H5 集中盘点 / 房间清点'],
               ['GET /rooms/enabled', '启用房间列表', 'H5 认领房间 / 选择负责房间'],
               ['POST /claims', '提交房间认领（含追加认领）', 'H5 认领房间'],
               ['GET /claims/mine', '查询我认领的房间', 'H5 集中盘点'],
               ['GET、PUT /manager-rooms', '店长负责房间的查询与保存（全量覆盖）', 'H5 我的房间 / 选择负责房间'],
               ['POST /recognition/upload', '上传标签照片，条码优先、局部十位数字 OCR 回退', 'H5 房间清点'],
               ['POST /host-photos/upload', '独立主机照片上传，仅做完整性校验', 'H5 房间清点（主机区域）'],
               ['POST /records/manual', '橙分支：手动输入编号建记录', 'H5 房间清点'],
               ['POST /records/no-code', '无码登记：无标签设备建档', 'H5 房间清点'],
               ['POST /records/{record_id}/confirm', '黄分支：确认或修改识别结果', 'H5 房间清点'],
               ['GET /rooms/{room_id}/records', '本房间记录列表（离场自查）', 'H5 房间清点 / 后台房间详情'],
               ['PUT /records/{record_id}', '编辑记录（H5 与后台共用，权限分支不同）', 'H5 房间清点 / 后台记录总览'],
               ['POST /records/{record_id}/damage 与 /damage/cancel', '标记损坏、取消损坏', 'H5 房间清点 / 后台记录总览'],
               ['DELETE /records/{record_id}', '删除误拍记录（软删除）', 'H5 房间清点 / 后台记录总览'],
               ['GET /rooms/{room_id}/pending', '提交前未处理项检查', 'H5 房间清点'],
               ['POST /submit/preview', '生成群消息预览（不改状态）', 'H5 群消息预览'],
               ['POST /rooms/{room_id}/submit', '提交房间（有未处理项需 force）', 'H5 群消息预览'],
               ['POST /feishu/send', '发送飞书群消息（逐条标记结果）', 'H5 群消息预览'],
               ['GET /asset-types 与 /asset-names', '资产类型搜索与名称自动补全', 'H5 房间清点（表单）']],
              [6.4, 5.6, 4.0])
    add_h2(doc, '6.3 后台管理接口（需先登录）')
    add_table(doc, '表 6　后台管理接口（含对应页面）', ['接口', '用途', '对应页面'],
              [['POST /admin/auth/login', '口令登录，成功后种下 admin_token Cookie（12 小时）', '后台登录页'],
               ['POST /admin/auth/logout', '登出并清除 Cookie', '后台（退出登录）'],
               ['GET /admin/dashboard', '批次进度看板数据（含房间改派弹窗）', '进度看板'],
               ['GET /batches', '历史批次列表', '批次管理 / 待办工作台（筛选）'],
               ['POST /admin/batches', '手动创建批次（同日期同类型已存在会提示）', '批次管理'],
               ['POST /admin/batches/{batch_id}/close', '结束批次（结束后只读）', '批次管理'],
               ['POST /admin/batches/{batch_id}/reopen', '重新打开已结束批次', '批次管理'],
               ['DELETE /admin/batches/{batch_id}?force=', '删除批次，非空批次需 force=1 连同记录与认领删除', '批次管理'],
               ['GET /admin/rooms', '房间列表（类型、楼层、启用状态、关键词筛选）', '房间管理'],
               ['GET、POST、PUT /admin/rooms/{room_id}', '房间详情、新增、编辑（编辑为全量更新）', '房间管理 / 房间详情'],
               ['POST /admin/rooms/{room_id}/enabled', '启用或停用房间', '房间管理'],
               ['POST /admin/rooms/batch-disable', '批量停用房间', '房间管理'],
               ['DELETE /admin/rooms/{room_id}', '删除房间，参数 force、scope（current_batch 或 all_history）、batch_id', '房间管理（范围对话框）'],
               ['POST /admin/claims/reassign', '房间认领改派', '进度看板（房间改派）'],
               ['GET /admin/todos', '待办聚合查询：不传 type 返回各分类计数，传 type 返回分页明细', '待办工作台'],
               ['GET /admin/records/recheck', '待补录记录筛选', '待办工作台（待补录数据口径）'],
               ['GET /admin/records', '记录总览（含补录、删除入口）', '记录总览'],
               ['POST /asset-types；POST /admin/asset-types/{dict_id}/disable；POST /admin/asset-types/merge', '类型新增、停用、合并', '资产类型字典'],
               ['GET /admin/exports/stocktake、/duplicate、/damage', '导出盘点表（有码/无码/主机同表）、重复编码清单、损坏清单（GET 下载，batch_id 必填）', '导出']],
              [6.4, 5.6, 4.0])
    add_h2(doc, '6.4 常见返回码')
    add_table(doc, '表 7　常见返回码', ['HTTP / code', '含义与页面表现'],
              [['200 / 0', '成功'],
               ['400 / 4000', '参数校验失败，表单内联提示'],
               ['400 / 4001', '提交时存在未处理项，需二次确认后强制提交'],
               ['401 / 4010', '后台未登录或登录过期，跳回登录页'],
               ['401 / 4011', '后台口令错误'],
               ['403 / 4030', '业务权限不足：未认领拍照、隔天 H5 操作等（隔天走后台补录）'],
               ['404 / 4040', '资源不存在或已删除'],
               ['409 / 4090', '同批次同房间同编号重复，弹出已拍记录'],
               ['409 / 4091', '房间被他人并发认领，认领页置灰刷新'],
               ['409 / 4092', '房间名称重复'],
               ['409 / 4093', '房间有记录或认领历史，不能直接删除，弹出删除范围确认'],
               ['409 / 4095', '批次非空不能直接删除，需勾选强制删除'],
               ['409 / 4096', '同日期同类型批次已存在'],
               ['423 / 4230', '批次已结束，只读状态'],
               ['413 / 4130', '照片超过 12MB'],
               ['415 / 4150', '图片格式不支持（仅 jpg、jpeg、png）'],
               ['503 / 5030', '识别引擎预热中，稍候重试'],
               ['504 / 5040', '识别超时，可重试'],
               ['500 / 5000', '服务器内部错误']],
              [3.4, 12.6])

    # 7 常见问题
    add_h1(doc, '7. 常见问题与处理')
    add_table(doc, '表 8　常见问题', ['现象', '原因与处理'],
              [['双击启动脚本后页面打不开', '按表 2 确认三个窗口全部就绪后再刷新；PC 后台地址需手动输入，脚本就绪后只会自动打开 H5 页面'],
               ['上传照片提示「识别服务启动中」', '后端首次启动需加载 OCR 模型，属正常预热，稍等 1～2 分钟后重试'],
               ['等待较久仍提示「识别服务启动中」，或识别一直失败', '看后端窗口（StreamGear-2-Backend）：出现红色报错就重启该窗口再试；仍不行查看 C:\\Users\\Demo\\Desktop\\StreamGear\\backend\\uvicorn.err.log 最后几行的报错内容，交给维护者处理。期间可用 H5 的手动输入编号与无码登记继续清点，不受影响'],
               ['手机打不开 H5 页面', '确认手机与电脑连同一 WiFi；IP 可能已变化，在电脑重新运行 ipconfig 并按 2.2 节更新地址；首次访问需在电脑上允许防火墙提示'],
               ['识别结果为橙色', '先重拍一次；仍失败会出现手动输入编号入口，重拍一次后即可使用'],
               ['提示照片过大或格式不支持', '单张不超过 12MB，仅支持 jpg、jpeg、png'],
               ['主机照片被拦截', '主机入口不识别编码，只检查完整性；重新拍摄完整、清晰的条形码图形和序列号区域，不要裁掉条码边缘'],
               ['删除房间时弹出「删除范围」选择', '房间有历史数据时的保护；按需二选一确认，不想删数据可改用停用'],
               ['操作提示「批次已结束，为只读状态」', '先在批次管理中重新打开该批次'],
               ['后台提示口令错误或登录过期', '口令为 change_me_admin；登录有效期 12 小时，过期重新登录'],
               ['看到房间 7101、7102 不在列表，或出现编号 2091070878 的记录', '本机为开发库，存在少量历史测试数据，不影响正常使用']],
              [6.0, 10.0])

    # 8 环境备忘
    add_h1(doc, '8. 本机环境备忘')
    body(doc, '本机各目录与关键配置的位置如下，供维护时快速定位。')
    add_table(doc, '表 9　本机环境', ['位置', '说明'],
              [['桌面「启动StreamGear.bat」与项目根目录 start-streamgear.ps1', '一键启动入口与主控脚本'],
               ['C:\\Users\\Demo\\Desktop\\StreamGear\\scripts', '三个服务的启动脚本'],
               ['C:\\Users\\Demo\\Desktop\\StreamGear\\frontend', '前端源码（端口 5173，H5 与后台页面均由它提供）'],
               ['C:\\Users\\Demo\\Desktop\\StreamGear\\backend', '后端源码 v0.4（端口 8000，接口与识别引擎）'],
               ['C:\\Users\\Demo\\Desktop\\StreamGear\\docs', '设计文档，其中 api-contract.md 为完整接口契约'],
               ['C:\\Users\\Demo\\Desktop\\StreamGear\\runtime\\mysql', '便携版 MySQL 8.0.29 数据库（端口 3306，库名 streamgear）'],
               ['C:\\Users\\Demo\\Desktop\\StreamGear\\backend\\app\\core\\config.py', '后台口令配置位置']],
              [6.6, 9.4])
    body(doc, '说明：本机数据库为开发环境，存在少量历史测试数据（如房间 7101、7102 已删除，当前测试批次含「测试」认领与编号 2091070878 的记录），正式演示或截图前可视需要清理。')

    doc.save(OUT)
    print('SAVED:', OUT)


if __name__ == '__main__':
    main()
