# -*- coding: utf-8 -*-
"""5 种消息模板、中文数量聚合、Q-30 统计口径（architecture 8.1 / PRD Q-30）。"""
from dataclasses import dataclass
from typing import Optional

from app.services import message_service


@dataclass
class FakeRoom:
    room_id: int = 1
    room_name: str = "7208"
    room_type: str = "live_room"


@dataclass
class FakeRec:
    status: str = "normal"
    is_damaged: int = 0
    asset_no: Optional[str] = None
    asset_type: str = ""
    asset_name: str = ""
    duplicate_ref_room: Optional[str] = None


# ---------------- 中文数量 ----------------
def test_cn_number():
    assert message_service.cn_number(1) == "一"
    assert message_service.cn_number(2) == "两"
    assert message_service.cn_number(3) == "三"
    assert message_service.cn_number(10) == "十"
    assert message_service.cn_number(11) == "11"


# ---------------- 模板 1：技术 × 直播间（无异常） ----------------
def test_tech_live_no_exception():
    r = message_service.build_message(
        [FakeRec(status="normal"), FakeRec(status="normal")], FakeRoom(), "tech")
    assert r["text"] == "7208 直播间设备 / 无异常"
    assert r["stats"]["total"] == 2


# ---------------- 模板 2：技术 × 库房/其他 ----------------
def test_tech_storage_no_exception():
    room = FakeRoom(room_name="演示库房", room_type="storage")
    r = message_service.build_message([FakeRec()], room, "tech")
    assert r["text"].startswith("演示库房 设备 / ")
    assert "直播间" not in r["text"]


def test_tech_other_room():
    room = FakeRoom(room_name="前台", room_type="other")
    r = message_service.build_message([FakeRec()], room, "tech")
    assert r["text"].startswith("前台 设备 / ")


# ---------------- 模板 3：店长 × 直播间 ----------------
def test_manager_live():
    r = message_service.build_message(
        [FakeRec(status="normal"), FakeRec(status="no_code", asset_type="灯罩", asset_name="")],
        FakeRoom(room_name="7101"), "store_manager")
    assert r["text"] == "7101 直播间设备自查：共 2 台 / 损坏 0 / 无码 1"


# ---------------- 模板 4：店长 × 库房/其他 ----------------
def test_manager_storage():
    room = FakeRoom(room_name="演示库房", room_type="storage")
    r = message_service.build_message([FakeRec()], room, "store_manager")
    assert r["text"] == "演示库房 设备自查：共 1 台 / 损坏 0 / 无码 0"


# ---------------- 无码明细 ----------------
def test_no_code_uses_name():
    recs = [FakeRec(status="no_code", asset_name="散热器", asset_type="补光灯")]
    r = message_service.build_message(recs, FakeRoom(), "tech")
    assert "散热器无码" in r["text"]


def test_no_code_falls_back_to_type():
    recs = [FakeRec(status="no_code", asset_name="", asset_type="灯罩")]
    r = message_service.build_message(recs, FakeRoom(), "tech")
    assert "灯罩无码" in r["text"]


# ---------------- 损坏聚合 ----------------
def test_damage_one():
    recs = [FakeRec(status="normal", is_damaged=1, asset_type="补光灯")]
    r = message_service.build_message(recs, FakeRoom(), "tech")
    assert "一损坏补光灯" in r["text"]


def test_damage_two_same_type():
    recs = [
        FakeRec(status="normal", is_damaged=1, asset_type="灯罩"),
        FakeRec(status="no_code", is_damaged=1, asset_type="灯罩", asset_name="x"),
    ]
    r = message_service.build_message(recs, FakeRoom(), "tech")
    assert "两个灯罩损坏" in r["text"]


def test_damage_three_same_type():
    recs = [FakeRec(status="normal", is_damaged=1, asset_type="支架") for _ in range(3)]
    r = message_service.build_message(recs, FakeRoom(), "tech")
    assert "三个支架损坏" in r["text"]


def test_damage_different_types():
    recs = [
        FakeRec(status="normal", is_damaged=1, asset_type="灯罩"),
        FakeRec(status="normal", is_damaged=1, asset_type="支架"),
    ]
    r = message_service.build_message(recs, FakeRoom(), "tech")
    text = r["text"]
    assert "一损坏灯罩" in text
    assert "一损坏支架" in text


# ---------------- 重复码 ----------------
def test_duplicate_clause():
    recs = [FakeRec(status="duplicate_code", asset_no="10995631",
                    duplicate_ref_room="7222")]
    r = message_service.build_message(recs, FakeRoom(), "tech")
    assert "编号10995631与7222重复" in r["text"]


def test_duplicate_clause_other_room_fallback():
    recs = [FakeRec(status="duplicate_code", asset_no="10995631",
                    duplicate_ref_room=None)]
    r = message_service.build_message(recs, FakeRoom(), "tech")
    assert "编号10995631与其他房间重复" in r["text"]


# ---------------- 明细顺序：无码 → 损坏 → 重复 ----------------
def test_detail_order():
    recs = [
        FakeRec(status="duplicate_code", asset_no="10995631", duplicate_ref_room="7222"),
        FakeRec(status="normal", is_damaged=1, asset_type="补光灯"),
        FakeRec(status="no_code", asset_name="散热器"),
    ]
    r = message_service.build_message(recs, FakeRoom(), "tech")
    text = r["text"]
    assert text.index("散热器无码") < text.index("一损坏补光灯") < text.index("编号10995631")


# ---------------- Q-30 统计口径 ----------------
def test_q30_counts_include_all():
    recs = [
        FakeRec(status="normal"),
        FakeRec(status="normal", is_damaged=1, asset_type="支架"),
        FakeRec(status="no_code", asset_type="灯罩"),
        FakeRec(status="duplicate_code", asset_no="10995631"),
        FakeRec(status="uncertain"),
    ]
    s = message_service.stats_of(recs)
    assert s.total == 5  # 含无码/损坏/重复/待补录
    assert s.damaged == 1
    assert s.no_code == 1
    assert s.duplicate == 1


def test_frozen_example_from_prd():
    """PRD 验收示例：7208 直播间设备 / 散热器无码 / 一损坏补光灯 / 编号...重复。"""
    recs = [
        FakeRec(status="no_code", asset_name="散热器"),
        FakeRec(status="normal", is_damaged=1, asset_type="补光灯"),
        FakeRec(status="duplicate_code", asset_no="10995631", duplicate_ref_room="7222"),
    ] + [FakeRec(status="normal") for _ in range(9)]
    r = message_service.build_message(recs, FakeRoom(), "tech")
    assert r["text"] == (
        "7208 直播间设备 / 散热器无码 / 一损坏补光灯 / 编号10995631与7222重复"
    )
    assert r["stats"]["total"] == 12
