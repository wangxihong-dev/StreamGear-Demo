# -*- coding: utf-8 -*-
"""编号正则三形态、数字内部空格/噪点、编号规范化（architecture 3.3 / 6.1）。"""
from app.recognition.extract import (
    extract_number_from_line,
    normalize_asset_no as ocr_normalize,
)
from app.services.dedup_service import normalize_asset_no as dedup_normalize


# ---------------- 三种冻结形态 ----------------
def test_10_digit_2024_prefix():
    number, hit = extract_number_from_line("资产编号：2091070878")
    assert number == "2091070878"
    assert hit is True


def test_10_digit_embedded_with_text():
    number, hit = extract_number_from_line("AVerMedia 圆刚 GC553 2091071463")
    assert number == "2091071463"
    assert hit is True


def test_8_digit_1000_prefix():
    number, hit = extract_number_from_line("编号 10995631")
    assert number == "10995631"
    assert hit is True


def test_wj_prefix():
    number, hit = extract_number_from_line("资产编号 WJ-A-B123")
    assert number == "WJ-A-B123"
    assert hit is True


def test_10_digit_not_greedy_beyond_boundary():
    # 前后额外数字不应被吞（边界断言）
    number, hit = extract_number_from_line("A2091070878")
    # 前面跟字母不构成 10 位形态（前置断言为非数字，字母允许），仍应提取到 10 位
    assert number == "2091070878"
    assert hit is True


# ---------------- 数字内部空格（半角/全角） ----------------
def test_spaces_inside_digits():
    number, hit = extract_number_from_line("2091 0714 63")
    assert number == "2091071463"
    assert hit is True


def test_full_width_space_inside_digits():
    number, hit = extract_number_from_line("2091　070　878")
    assert number == "2091070878"
    assert hit is True


# ---------------- 噪点打断（弱证据，不命中冻结正则） ----------------
def test_noise_dots_between_digits():
    number, hit = extract_number_from_line("编号 20910.0299")
    assert number == "209100299"
    assert hit is False  # 9 位弱证据，黄分支


def test_nine_digit_missing_leading():
    number, hit = extract_number_from_line("091070416")
    assert number == "091070416"
    assert hit is False


def test_no_number():
    number, hit = extract_number_from_line("铁三角 ATH-M50x 专业监听耳机")
    assert number == ""
    assert hit is False


def test_short_digits_ignored():
    # 不足 6 位的普通数字不应被当编号
    number, hit = extract_number_from_line("数量 3 台")
    assert number == ""


# ---------------- OCR 侧规范化 ----------------
def test_ocr_normalize_trims_half_width():
    assert ocr_normalize("  2091070878 ") == "2091070878"


def test_ocr_normalize_trims_full_width():
    assert ocr_normalize("\u30002091070878\u3000") == "2091070878"


def test_ocr_normalize_none():
    assert ocr_normalize(None) == ""


# ---------------- 查重侧规范化（trim 含全角空格，不转大小写） ----------------
def test_dedup_normalize_keeps_case():
    assert dedup_normalize("  AbC-01 ") == "AbC-01"


def test_dedup_normalize_full_width_space():
    assert dedup_normalize("\u3000WJ-A-1\u3000") == "WJ-A-1"


def test_dedup_normalize_keeps_leading_zero():
    assert dedup_normalize("091070416") == "091070416"


def test_dedup_normalize_empty():
    assert dedup_normalize(None) == ""
    assert dedup_normalize("   ") == ""
