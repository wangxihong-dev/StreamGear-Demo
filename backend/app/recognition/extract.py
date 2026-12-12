# -*- coding: utf-8 -*-
"""
编号提取、置信度分级、A/B 型字段提取（architecture 3.3 / 3.4 / 3.5）。

纪律：
- 编号正则**只用于置信度证据，不拦截任何格式**（3.3 规则 1）；
- 数字序列内部去空格仅用于匹配，疑似编号黄分支仍由人工确认；
- 所有字段"自动带出、可人工修改"，匹配不到不报错、不阻塞（3.5）。

本模块为纯函数（无 IO、无框架依赖），是单测重点。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.recognition.ocr import OcrLine

# ---------------------------------------------------------------------------
# 编号正则（architecture 3.3，冻结）
# ---------------------------------------------------------------------------
RE_NUM_10 = re.compile(r"(?<!\d)20\d{8}(?!\d)")  # 10 位，2024 开头
RE_NUM_8 = re.compile(r"(?<!\d)10\d{6}(?!\d)")  # 8 位，1000 开头
RE_WJ = re.compile(r"WJ-[A-Za-z]-\w+")
# 通用数字串（正则未命中时作为"疑似编号"候选，6~12 位）
RE_GENERIC_DIGITS = re.compile(r"(?<![A-Za-z0-9])\d{6,12}(?![A-Za-z0-9])")

# 仅数字之间的空白（含全角空格），用于"数字序列内部去空格"尝试
RE_SPACE_INSIDE_DIGITS = re.compile(r"(?<=\d)[\s\u3000]+(?=\d)")

# OCR 把数字误读成噪点符号（"20910.0299" 里的 "7" 读成 "."、"20910/0592" 里的
# "7" 读成 "/"），匹配“数字开头、数字结尾，中间夹杂数字与噪点符号”的片段。
RE_DIGITS_WITH_NOISE = re.compile(
    r"\d[\d\s.,/'\\·・･:：;；'`\"_-]*\d"
)
RE_NOISE_CHARS = re.compile(r"[\s.,/'\\·・･:：;；'`\"_-]+")


def normalize_asset_no(s: Optional[str]) -> str:
    """编号规范化（architecture 6.1）：去首尾半角/全角空格，不转大小写、不改前导零。"""
    if s is None:
        return ""
    return s.strip().strip("\u3000").strip()


def _despace_digits(line: str) -> str:
    """仅删除数字序列内部的空格（如 '2091 0714 63' → '2091071463'），其余不动。"""
    return RE_SPACE_INSIDE_DIGITS.sub("", line)


def _denoise_digit_runs(line: str) -> str:
    """把“数字夹杂 OCR 噪点符号”的片段压成纯数字（只保留数字，不增加字符）。

    仅处理同时含噪点符号、且压出的数字 >=6 的片段，避免把普通文字误当编号。
    """
    def repl(m: re.Match) -> str:
        raw = m.group(0)
        if not re.search(r"[.,/'\\·・･:：;；'`\"_-]", raw):
            return raw
        digits = RE_NOISE_CHARS.sub("", raw)
        return digits if len(digits) >= 6 else raw

    return RE_DIGITS_WITH_NOISE.sub(repl, line)


@dataclass
class NumberCandidate:
    """某个方向上提取到的编号候选。"""

    number: str
    raw_line: str
    score: float  # 编号所在文本行的行级置信度（逐字符置信度的代理）
    angle: int
    line_index: int
    regex_hit: bool
    bbox: Optional[tuple] = None


def extract_number_from_line(line: str) -> tuple[str, bool]:
    """从单行文本提取编号候选，返回 (编号, 是否命中冻结正则)。

    顺序：WJ 前缀 → 10 位 → 8 位；都未命中再尝试通用 6~12 位数字串。
    数字内部空格做去空格尝试。
    """
    # 先在原始行上匹配字母前缀
    m = RE_WJ.search(line)
    if m:
        return normalize_asset_no(m.group()), True

    # 冻结正则先在原始行上匹配：避免去空格把相邻数字 token
    # （如 "GC553 2091071463"）粘连成超长数字串后反而失配
    for pattern in (RE_NUM_10, RE_NUM_8):
        m = pattern.search(line)
        if m:
            return normalize_asset_no(m.group()), True

    despaced = _despace_digits(line)
    for pattern in (RE_NUM_10, RE_NUM_8):
        m = pattern.search(despaced)
        if m:
            return normalize_asset_no(m.group()), True

    # 未命中冻结正则：仅作为疑似编号（黄分支），同样先原始行再去空格
    m = RE_GENERIC_DIGITS.search(line)
    if m:
        return normalize_asset_no(m.group()), False

    m = RE_GENERIC_DIGITS.search(despaced)
    if m:
        return normalize_asset_no(m.group()), False

    # 数字被 OCR 噪点符号打断（如 "20910.0299"），去噪后再试，仍只作弱证据
    denoised = _denoise_digit_runs(despaced)
    if denoised != despaced:
        m = RE_GENERIC_DIGITS.search(denoised)
        if m:
            return normalize_asset_no(m.group()), False
    return "", False


def extract_candidates(lines: List[OcrLine], angle: int) -> List[NumberCandidate]:
    """一个方向 OCR 行 → 所有编号候选（每行至多一个，按优先级）。"""
    out: List[NumberCandidate] = []
    for idx, line in enumerate(lines):
        number, regex_hit = extract_number_from_line(line.text)
        if number:
            out.append(
                NumberCandidate(
                    number=number,
                    raw_line=line.text,
                    score=line.score,
                    angle=angle,
                    line_index=idx,
                    regex_hit=regex_hit,
                    bbox=line.bbox,
                )
            )
    return out


def best_candidate(cands: List[NumberCandidate]) -> Optional[NumberCandidate]:
    """同方向多个候选时，优先正则命中，再按置信度。"""
    if not cands:
        return None
    return sorted(cands, key=lambda c: (c.regex_hit, c.score), reverse=True)[0]


# ---------------------------------------------------------------------------
# 置信度分级（architecture 3.4）
# ---------------------------------------------------------------------------
@dataclass
class Classification:
    branch: str  # green / yellow / orange
    asset_no: str
    confidence: Optional[str]  # high / medium / None
    suspect_positions: List[int] = field(default_factory=list)
    used_angle: int = 0
    line_index: int = -1
    regex_hit: bool = False


def _suspect_positions(base: str, other: str) -> List[int]:
    """等长字符串逐字符比对，返回不一致位置（0 起）；长度不等则无法定位。"""
    if len(base) != len(other):
        return []
    return [i for i, (a, b) in enumerate(zip(base, other)) if a != b]


def classify(
    candidates_by_angle: Dict[int, Optional[NumberCandidate]],
    green_min: float = 0.85,
    yellow_min: float = 0.60,
) -> Classification:
    """多方向候选 → 绿/黄/橙分级。

    绿（OCR）：≥2 个方向提取到完全相同编号、逐字符置信度（行级代理）最小值 ≥ 阈值、
    命中冻结正则。其余只要存在候选即为黄（疑似位标注、人工确认）；无候选为橙。
    """
    valid = [c for c in candidates_by_angle.values() if c is not None]
    if not valid:
        return Classification(
            branch="orange", asset_no="", confidence=None, used_angle=0, line_index=-1
        )

    # 按编号分组
    groups: Dict[str, List[NumberCandidate]] = {}
    for c in valid:
        groups.setdefault(c.number, []).append(c)

    # 选出支持方向最多、组内最低分最高、正则命中的组
    def group_key(g: List[NumberCandidate]):
        return (
            len(g),
            min(c.score for c in g),
            1 if all(c.regex_hit for c in g) else 0,
            max(c.score for c in g),
        )

    best_num, best_group = max(groups.items(), key=lambda kv: group_key(kv[1]))
    base = sorted(best_group, key=lambda c: c.score, reverse=True)[0]
    min_score = min(c.score for c in best_group)

    # 绿：≥2 方向一致 + 全部正则命中 + 最低分达标
    if len(best_group) >= 2 and min_score >= green_min and all(c.regex_hit for c in best_group):
        return Classification(
            branch="green",
            asset_no=best_num,
            confidence="high",
            suspect_positions=[],
            used_angle=base.angle,
            line_index=base.line_index,
            regex_hit=True,
        )

    # 黄：存在候选但不满足绿。疑似位：取不同编号、等长、置信度最高的另一个候选比对
    others = sorted(
        [c for c in valid if c.number != best_num],
        key=lambda c: c.score,
        reverse=True,
    )
    suspect: List[int] = []
    shown = best_num
    if others:
        other = others[0]
        suspect = _suspect_positions(best_num, other.number)
        if suspect:
            shown = "".join(
                "?" if i in suspect else ch for i, ch in enumerate(best_num)
            )
    # 单方向且置信度不足以绿：行级置信度无法定位到字符，不强行标疑似位
    return Classification(
        branch="yellow",
        asset_no=shown,
        confidence="medium",
        suspect_positions=suspect,
        used_angle=base.angle,
        line_index=base.line_index,
        regex_hit=base.regex_hit,
    )


# ---------------------------------------------------------------------------
# A/B 型字段提取（architecture 3.5，允许粗糙）
# ---------------------------------------------------------------------------
# 预置 11 类资产类型的关键词/别名（canonical 名称与字典种子一致）
ASSET_TYPE_KEYWORDS: Dict[str, List[str]] = {
    "补光灯": ["补光灯", "柔光灯", "常亮灯", "补光"],
    "相机": ["相机", "摄像头", "单反", "微单"],
    "镜头": ["镜头"],
    "采集卡": ["采集卡", "视频采集", "采集器"],
    "监视器": ["监视器", "显示器", "监视屏"],
    "支架": ["相机支架", "三脚架", "灯架", "支架", "云台"],
    "麦克风": ["麦克风", "话筒", "无线麦", "麦"],
    "路由器": ["路由器", "无线AP", "路由"],
    "灯罩": ["柔光箱", "柔光罩", "灯箱", "灯罩"],
    "散热器": ["散热风扇", "散热器", "散热"],
    "观摩台": ["观摩台", "演示台", "展台"],
}

# 品牌关键词（canonical 品牌名 → 关键词）
BRAND_KEYWORDS: Dict[str, List[str]] = {
    "南冠": ["南冠", "Nanlite", "nanlite"],
    "圆刚": ["圆刚", "AVerMedia", "avermedia", "AverMedia"],
    "金贝": ["金贝", "JINBEI", "Jinbei"],
    "大疆": ["大疆", "DJI", "dji"],
    "铁三角": ["铁三角", "Audio-Technica", "audio-technica"],
    "神牛": ["神牛", "Godox", "godox"],
    "索尼": ["索尼", "SONY", "sony"],
    "佳能": ["佳能", "Canon", "canon"],
    "海康威视": ["海康威视", "HIKVISION", "海康"],
    "罗德": ["罗德", "RODE", "rode"],
    "绿联": ["绿联", "UGREEN", "ugreen"],
    "罗技": ["罗技", "Logitech", "logitech"],
    "联想": ["联想", "Lenovo", "lenovo"],
    "华为": ["华为", "HUAWEI", "huawei"],
    "小米": ["小米", "Xiaomi", "xiaomi"],
    "三星": ["三星", "SAMSUNG", "samsung"],
    "适马": ["适马", "Sigma", "sigma"],
    "腾龙": ["腾龙", "Tamron", "tamron"],
}

# 标签上品牌栏常写“通用”，属于有效品牌值
GENERIC_BRAND_TOKEN = "通用"

# SKU 邻近正则：字母数字混合、含连字符（如 GC553-g2）
RE_SKU_HYPHEN = re.compile(r"[A-Za-z0-9]{2,}-[A-Za-z0-9\-]{1,}")
# 中文品牌后紧跟数字（如 南冠150、FS-150 之外的 资产SKU）
RE_SKU_CN_DIGIT = re.compile(r"(?:SKU|型号|资产SKU|产品型号)\s*[:：]?\s*([\u4e00-\u9fa5A-Za-z0-9\-]{2,})")

# 字段标签（出现在文本行内，冒号后为值）
TYPE_LABELS = ["资产类型", "类型"]
BRAND_LABELS = ["品牌", "品牌名称"]
SKU_LABELS = ["资产SKU", "SKU", "产品型号", "型号"]
NAME_LABELS = ["资产名称", "名称", "设备名称"]
NUMBER_LABELS = ("资产编号", "资产编码", "编号", "条码", "二维码", "序列号")


@dataclass
class TagFields:
    asset_type: str = ""
    brand: str = ""
    sku: str = ""
    asset_name: str = ""


def _label_value(line: str, labels: List[str]) -> Optional[str]:
    """取“标签[：:]值”或“标签 值”中的值部分。

    标签存在但值为空时返回 ""（便于调用方取下一行）；标签不存在返回 None。
    """
    for label in labels:
        if label in line:
            value = line.split(label, 1)[1]
            value = re.sub(r"^[\s:：\-]+", "", value).strip()
            return value
    return None


_ALL_LABELS = TYPE_LABELS + BRAND_LABELS + SKU_LABELS + NAME_LABELS


def _clean_value(text: str) -> str:
    text = text.strip().strip(":：").strip()
    return re.split(r"[\s,，;；]", text)[0]


def _is_label_line(text: str) -> bool:
    return any(lbl in text for lbl in _ALL_LABELS)


def _next_line_value(ordered: List[OcrLine], pos: int) -> str:
    """标签行值为空时，取下一行文本（OCR 常把值断到下一行）。"""
    if pos + 1 < len(ordered) and not _is_label_line(ordered[pos + 1].text):
        return _clean_value(ordered[pos + 1].text)
    return ""


def _adjacent_value(ordered: List[OcrLine], pos: int) -> str:
    """标签行值为空时取邻近非标签行：先上一行（部分标签把值排在标签上方），再下一行。"""
    if pos - 1 >= 0 and not _is_label_line(ordered[pos - 1].text):
        val = _clean_value(ordered[pos - 1].text)
        if val and not any(lbl in val for lbl in NUMBER_LABELS):
            return val
    return _next_line_value(ordered, pos)


def _match_type(text: str) -> Optional[str]:
    """在文本中匹配预置资产类型（优先长别名，避免“灯罩”与“补光灯”短串误判）。"""
    best: Optional[tuple] = None
    for canonical, aliases in ASSET_TYPE_KEYWORDS.items():
        for alias in aliases:
            if alias in text:
                # 优先命中“资产类型”标签行；否则按别名长度
                if best is None or len(alias) > best[1]:
                    best = (canonical, len(alias))
    return best[0] if best else None


def _match_brand(text: str) -> Optional[str]:
    for canonical, aliases in BRAND_KEYWORDS.items():
        if any(alias in text for alias in aliases):
            return canonical
    return None


def _clean_brand_value(value: str) -> str:
    """品牌标签值归一：关键词命中取 canonical；“通用”取通用；其余脏值留空。

    竖排标签 OCR 会把相邻栏目读成一串（如“相机支架品牌通用”），
    此时整串当品牌会污染台账，宁可留空让人工补。
    """
    if not value:
        return ""
    matched = _match_brand(value)
    if matched:
        return matched
    if GENERIC_BRAND_TOKEN in value:
        return GENERIC_BRAND_TOKEN
    token = re.split(r"[\s,，;；/]", value)[0]
    if len(token) <= 8 and not _is_label_line(token):
        return token
    return ""


def _sorted_lines(lines: List[OcrLine]) -> List[OcrLine]:
    """按 y 中心、再 x 排序（PaddleOCR 大体有序，这里做兜底）。"""
    def key(line: OcrLine):
        if line.bbox:
            x0, y0, x1, y1 = line.bbox
            return ((y0 + y1) / 2, x0)
        return (0, 0)

    return sorted(lines, key=key)


def _is_noise(line: str) -> bool:
    """排除明显不是名称/字段的行。"""
    n, _ = extract_number_from_line(line)
    return bool(n) or any(lbl in line for lbl in NUMBER_LABELS) or "SKU" in line


def find_sku(lines: List[OcrLine], number_line_index: int) -> str:
    """编号行之外、与品牌/类型版面邻近的 SKU 串。"""
    # 1) 标签值
    for line in lines:
        for label in SKU_LABELS:
            value = _label_value(line.text, [label])
            if value:
                value = re.split(r"[\s,，;；]", value)[0]
                return value
    # 2) 连字符串（编号行附近 ±2 行）
    for idx, line in enumerate(lines):
        if abs(idx - number_line_index) <= 2:
            m = RE_SKU_HYPHEN.search(line.text)
            if m and m.group() != _safe_number(lines, number_line_index):
                return m.group()
    return ""


def _safe_number(lines: List[OcrLine], number_line_index: int) -> str:
    if 0 <= number_line_index < len(lines):
        number, _ = extract_number_from_line(lines[number_line_index].text)
        return number
    return ""


def _longest_chinese_name_near(lines: List[OcrLine], number_line_index: int) -> str:
    """B 型：编号行邻近（通常在上方）的最长中文文本行。"""
    candidates = []
    for idx, line in enumerate(lines):
        if idx == number_line_index or _is_noise(line.text):
            continue
        if number_line_index >= 0 and abs(idx - number_line_index) > 3:
            continue
        chinese = re.findall(r"[\u4e00-\u9fa5]", line.text)
        # 去掉“资产名称：”等前缀
        text = line.text
        for label in NAME_LABELS:
            if label in text:
                text = _label_value(text, [label]) or text
        text = text.strip()
        if len(chinese) >= 2:
            # 上方行优先（idx 更小），再按中文长度
            above_bonus = 1 if idx < number_line_index else 0
            candidates.append((above_bonus, len(chinese), text))
    if not candidates:
        return ""
    return sorted(candidates, key=lambda x: (x[0], x[1]), reverse=True)[0][2]


def extract_fields(lines: List[OcrLine], number_line_index: int) -> TagFields:
    """从最佳方向 OCR 行提取 A/B 型字段（自动带出，可人工改）。"""
    ordered = _sorted_lines(lines)
    # 排序后编号行索引需要重算
    if number_line_index >= 0 and number_line_index < len(lines):
        number_line_text = lines[number_line_index].text
        try:
            number_line_index = next(i for i, l in enumerate(ordered) if l.text == number_line_text)
        except StopIteration:
            number_line_index = -1

    asset_type = ""
    brand = ""
    sku = ""
    name_from_label = ""

    # 1) 标签行精确提取；标签值为空时取下一行（OCR 常把值断到下一行）
    for pos, line in enumerate(ordered):
        value = _label_value(line.text, TYPE_LABELS)
        if value is not None and not asset_type:
            asset_type = _match_type(value) or re.split(r"[\s,，;；/]", value)[0]
            if not asset_type:
                asset_type = _next_line_value(ordered, pos)
        value = _label_value(line.text, BRAND_LABELS)
        if value is not None and not brand:
            brand = _clean_brand_value(value)
            if not brand:
                brand = _match_brand(_next_line_value(ordered, pos)) or ""
        value = _label_value(line.text, SKU_LABELS)
        if value is not None and not sku:
            sku = _clean_value(value) if value else _adjacent_value(ordered, pos)
        value = _label_value(line.text, NAME_LABELS)
        if value is not None and not name_from_label:
            name_from_label = value.strip() or _next_line_value(ordered, pos)

    # 2) 关键词整体兜底。资产类型的关键词兜底要排除“资产名称”行，
    #    避免 B 型“补光灯罩”这类名称里的子串（补光灯/灯罩）被误判为类型。
    type_probe_text = "\n".join(
        l.text for l in ordered if not any(lbl in l.text for lbl in NAME_LABELS)
    )
    if not asset_type:
        asset_type = _match_type(type_probe_text) or ""
    all_text = "\n".join(l.text for l in ordered)
    if not brand:
        brand = _match_brand(all_text) or ""
    if not sku:
        sku = find_sku(ordered, number_line_index)

    # 3) 名称：A 型“品牌+SKU+类型”拼接；拼不出再按 B 型取邻近最长中文行
    raw_parts = [p for p in (brand, sku, asset_type) if p]
    parts = [
        p
        for i, p in enumerate(raw_parts)
        if not any(p != q and p in q for q in raw_parts)
    ]
    asset_name = ""
    if asset_type or brand or sku:
        asset_name = " ".join(parts)
    if name_from_label:
        asset_name = name_from_label
    if not asset_name:
        asset_name = _longest_chinese_name_near(ordered, number_line_index)

    return TagFields(
        asset_type=asset_type,
        brand=brand,
        sku=sku,
        asset_name=asset_name,
    )
